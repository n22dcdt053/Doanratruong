/* Khung chay chung cho STM32H747 (Portenta H7, loi M7): 20 mau UCI nhung san, 6 logits,
 * so voi tham chieu C tren PC. HAR_MODEL: 0 = khong mo hinh, 1 = Mamba huan luyen lai, 2 = MLP.
 * Chua nap len bo that: chi dung de lay Flash / RAM tinh khi bien dich. */
#include <Arduino.h>
#include <math.h>

extern "C"
{
#if HAR_MODEL == 1
#include "../../../MambaLite-Micro/csrc/matrix.c"
#include "../../../MambaLite-Micro/csrc/tensor.c"
#include "../../common/mamba.c"
#include "../../common/mambahar.c"
#include "uci_samples.h"
#define FWD(s, lg) mambahar_forward_logits((float *)uci_samples[s], lg)
#define REF uci_host_logits
#define REF_PRED uci_host_pred
#elif HAR_MODEL == 2
#include "../../common/mlp_har.c"
#include "mlp_samples.h"
#define FWD(s, lg) mlp_har_forward_logits(mlp_samples[s], lg)
#define REF mlp_ref_logits
#define REF_PRED mlp_ref_pred
#endif
}

void setup()
{
    Serial.begin(115200);
    delay(3000);
}

void loop()
{
#if HAR_MODEL
    for (int s = 0; s < 20; s++) {
        float lg[6] = {0}, maxd = 0;
        uint32_t t0 = micros();
        int pred = FWD(s, lg);
        uint32_t dt = micros() - t0;
        for (int c = 0; c < 6; c++)
            maxd = fmaxf(maxd, fabsf(lg[c] - REF[s][c]));
        Serial.print(s); Serial.print(',');
        Serial.print(pred); Serial.print(',');
        Serial.print((int)REF_PRED[s]); Serial.print(',');
        Serial.print(maxd, 9); Serial.print(',');
        Serial.println(dt);
    }
#endif
    Serial.println("DONE");
    delay(10000);
}
