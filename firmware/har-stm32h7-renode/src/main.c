/* Firmware bare-metal cho STM32H747 (loi M7), CHI de chay trong trinh mo phong Renode.
 * Doc N mau x 570 float32 tu 0x60000000, in "idx,pred,6 logits dang hex" ra USART1.
 * HAR_MODEL: 1 = Mamba huan luyen lai, 2 = MLP. Khong do thoi gian va nang luong. */
#include <stdint.h>
#include <stddef.h>
#include <errno.h>
#include <sys/types.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#if HAR_MODEL == 1
#include "../../../MambaLite-Micro/csrc/matrix.c"
#include "../../../MambaLite-Micro/csrc/tensor.c"
#include "../../common/mamba.c"
#include "../../common/mambahar.c"
#define FWD(x, lg) mambahar_forward_logits(x, lg)
#else
#include "../../common/mlp_har.c"
#define FWD(x, lg) mlp_har_forward_logits(x, lg)
#endif

#define REG(a) (*(volatile uint32_t *)(a))
#define SAMPLES ((float *)0x60000000)
#define N_SAMPLES REG(0x60700000)

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss, _end, _heap_limit;
static char *brk_now = (char *)&_end;

void *_sbrk(ptrdiff_t n)
{
    if (brk_now + n > (char *)&_heap_limit) { errno = ENOMEM; return (void *)-1; }
    char *old = brk_now;
    brk_now += n;
    return old;
}

static void put(const char *s)
{
    while (*s) {
        while (!(REG(0x4001101C) & (1u << 7))) { }
        REG(0x40011028) = (uint8_t)*s++;
    }
}

static void put_hex(uint32_t v)
{
    char b[9];
    for (int i = 0; i < 8; i++) b[i] = "0123456789abcdef"[(v >> (28 - 4 * i)) & 15];
    b[8] = 0;
    put(b);
}

static void put_int(int v)
{
    char b[12], *p = b + 11;
    unsigned u = v < 0 ? 0u - (unsigned)v : (unsigned)v;
    *p = 0;
    do { *--p = '0' + u % 10; u /= 10; } while (u);
    if (v < 0) *--p = '-';
    put(p);
}

/* Bao cho script tren PC biet da xong: 1 = du mau, 2 = loi CPU */
#ifdef DEM_LENH /* WFI de vong cho khong bi dem vao so lenh */
static void het(uint32_t ma) { REG(0x60700004) = ma; for (;;) __asm volatile("wfi"); }
#else
static void het(uint32_t ma) { REG(0x60700004) = ma; for (;;) { } }
#endif

int main(void)
{
    REG(0x40011000) = (1u << 3) | 1u; /* USART1: TE, UE */
    put("START\n");
    int n = (int)N_SAMPLES;
    for (int s = 0; s < n; s++) {
        float lg[6] = {0};
#if defined(DEM_LENH) && DEM_LENH == 0 /* chay khong suy luan, de tru phan khung */
        int pred = 0;
#else
        int pred = FWD(SAMPLES + 570 * s, lg);
#endif
        put_int(s); put(","); put_int(pred);
        for (int c = 0; c < 6; c++) {
            uint32_t u;
            memcpy(&u, &lg[c], 4);
            put(","); put_hex(u);
        }
        put("\n");
    }
    put("DONE,"); put_int(brk_now - (char *)&_end); put("\n");
    het(1);
}

void Reset_Handler(void)
{
    REG(0xE000ED88) |= 0xFu << 20; /* bat FPU truoc khi goi C */
    __asm volatile("dsb\n isb");
    for (uint32_t *s = &_sidata, *d = &_sdata; d < &_edata;) *d++ = *s++;
    for (uint32_t *d = &_sbss; d < &_ebss;) *d++ = 0;
    main();
}

static void Fault_Handler(void) { put("FAULT\n"); het(2); }

__attribute__((section(".isr_vector"), used)) static void (*const vec[16])(void) = {
    (void (*)(void))0x20020000, Reset_Handler, Fault_Handler, Fault_Handler,
    Fault_Handler, Fault_Handler, Fault_Handler};
