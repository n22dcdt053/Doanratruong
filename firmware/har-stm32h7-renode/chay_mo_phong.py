"""Bien dich va chay Mamba/MLP tren STM32H747 mo phong bang Renode, roi so tung logits voi ban C tren PC.

  py -3 chay_mo_phong.py                  # ca hai mo hinh, 20 mau
  py -3 chay_mo_phong.py --mau 2947       # du tap kiem tra, chia nhieu tien trinh
  py -3 chay_mo_phong.py --mau 2947 --tat-fma   # bien dich khong dung lenh nhan-cong gop, de tim nguon sai so

Ket qua chi cho biet DO KHOP. Renode khong mo phong thoi gian va nang luong cua chip that.
"""
import argparse, csv, datetime, hashlib, os, pathlib, re, socket, struct, subprocess, sys, tempfile, time

P = pathlib.Path(__file__).resolve().parent
R = P.parents[1]
GCC = pathlib.Path.home() / ".platformio/packages/toolchain-gccarmnoneeabi/bin/arm-none-eabi-gcc.exe"
RENODE = R.parent / "renode_portable/renode_1.17.1-portable/renode.exe"
REF = {"mamba": R / "ml/results/mamba_retrained/mamba_c_logits_test.csv", "mlp": R / "ml/results/mlp_c_logits_test.csv"}
F32 = R / "firmware/host/logs/uci_test.f32"
ROW = 570 * 4


def build(m, out, them=()):
    inc = ["ml/results/mamba_retrained", "firmware/common", "MambaLite-Micro/csrc",
           "MambaLite-Micro/examples/mambahar-arduino-6/include"]
    elf = out / f"{m}.elf"
    subprocess.run([str(GCC), "-std=gnu11", "-Os", "-mcpu=cortex-m7", "-mthumb", "-mfloat-abi=softfp",
                    "-mfpu=fpv5-d16", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
                    f"-DHAR_MODEL={1 if m == 'mamba' else 2}", *them, *[f"-I{R / i}" for i in inc],
                    str(P / "src/main.c"), "-T", str(P / "stm32h747.ld"), "-nostartfiles",
                    "--specs=nosys.specs", "-lm", "-o", str(elf)], check=True, stderr=subprocess.DEVNULL)
    return elf


def start(elf, data, n, k, out, cong=41230):
    b, u, s = out / f"{elf.stem}_{k}.f32", out / f"{elf.stem}_{k}.txt", out / f"{elf.stem}_{k}.resc"
    b.write_bytes(data)
    w = lambda p: str(p).replace("\\", "/")
    s.write_text(f"""using sysbus
mach create
machine LoadPlatformDescription @platforms/cpus/stm32h747.repl
usart1 CreateFileBackend @{w(u)} true
sysbus LoadELF @{w(elf)}
sysbus LoadBinary @{w(b)} 0x60000000
sysbus WriteDoubleWord 0x60700000 {n}
cpu VectorTableOffset 0x08000000
emulation SetGlobalAdvanceImmediately true
start
""")
    log = open(out / f"{elf.stem}_{k}.log", "w")
    p = subprocess.Popen([str(RENODE), "--disable-xwt", "--plain", "--port", str(cong + k), str(s)],
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=RENODE.parent)
    return p, u, cong + k


def cho_xong(p, port, han):
    """Hoi co bao xong o 0x60700004 qua cong monitor, roi cho Renode thoat de nha tep ket qua."""
    s = None
    while time.time() < han and p.poll() is None:
        try:
            s = s or socket.create_connection(("127.0.0.1", port), 2)
            s.settimeout(3)
            s.sendall(b"sysbus ReadDoubleWord 0x60700004\n")
            time.sleep(1)
            if re.search(rb"0x0000000[12]\b", s.recv(65536)):
                s.sendall(b"quit\n")
                p.wait(20)
                return True
        except OSError:
            time.sleep(1)
        except subprocess.TimeoutExpired:
            break
    p.kill()
    p.wait()
    return False


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--mo-hinh", choices=["mamba", "mlp"], nargs="+", default=["mamba", "mlp"])
    a.add_argument("--mau", type=int, default=20)
    a.add_argument("--tien-trinh", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    a.add_argument("--han", type=int, default=3600, help="gioi han giay moi mo hinh")
    a.add_argument("--tat-fma", action="store_true", help="them -ffp-contract=off")
    a.add_argument("--cong", type=int, default=41230, help="cong monitor dau tien, doi khi chay song song")
    a = a.parse_args()
    them, ten = (["-ffp-contract=off"], "renode_tat_fma") if a.tat_fma else ([], "renode")
    raw = F32.read_bytes()
    N = min(a.mau, len(raw) // ROW)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    ok, L = True, [f"Mo phong STM32H747 (loi Cortex-M7) bang Renode 1.17.1 | {ts}",
                   "Day la ket qua MO PHONG, khong phai do tren bo. Khong dung cho thoi gian va nang luong.",
                   "Co bien dich them: " + (" ".join(them) or "khong")]
    for m in a.mo_hinh:
        out = pathlib.Path(tempfile.mkdtemp(prefix="renode_har_"))
        elf = build(m, out, them)
        T = min(a.tien_trinh, N)
        cut = [N * k // T for k in range(T + 1)]
        t0 = time.time()
        J = [start(elf, raw[cut[k] * ROW:cut[k + 1] * ROW], cut[k + 1] - cut[k], k, out, a.cong) for k in range(T)]
        rows, heap, err = {}, set(), None
        try:
            for k, (p, u, port) in enumerate(J):
                cho_xong(p, port, t0 + a.han)
                t = u.read_text(errors="replace") if u.exists() else ""
                if "\nDONE," not in t or "FAULT" in t:
                    err = f"tien trinh {k} hong hoac qua han; xem {out}"
                    break
                for l in t.split():
                    f = l.split(",")
                    if f[0] == "DONE":
                        heap.add(int(f[1]))
                    elif len(f) == 8:
                        rows[cut[k] + int(f[0])] = (int(f[1]), [struct.unpack(">f", bytes.fromhex(x))[0] for x in f[2:]])
        finally:
            for p, *_ in J:
                p.kill()
        if err or len(rows) != N:
            print("LOI:", m, err or f"thieu mau: {len(rows)}/{N}")
            ok = False
            continue
        ref = list(csv.reader(open(REF[m], encoding="utf-8")))
        ref = {int(r[0]): (int(r[1]), [float(x) for x in r[2:8]]) for r in ref if r and r[0].isdigit()}
        d = [abs(x - y) for i in rows for x, y in zip(rows[i][1], ref[i][1])]
        bad = sum(rows[i][0] != ref[i][0] for i in rows)
        f4 = lambda x: struct.pack('<f', x)
        bit = sum(f4(x) == f4(y) for i in rows for x, y in zip(rows[i][1], ref[i][1]))
        qua = sum(max(abs(x - y) for x, y in zip(rows[i][1], ref[i][1])) > 1e-4 for i in rows)
        L += [f"[{m}] {N} mau | lech nhan so voi PC: {bad}/{N} | max|dlogit|={max(d):.3e} | MAE={sum(d) / len(d):.3e}"
              f" | trung tung bit FP32: {bit}/{len(d)} logit | mau co sai so > 1e-4: {qua}"
              f" | heap xin tu sbrk: {max(heap)} B | elf sha256 {hashlib.sha256(elf.read_bytes()).hexdigest()[:16]}"
              f" | may tinh chay {time.time() - t0:.0f} s"]
        with open(P / f"logs/{ten}_{m}_{N}_{ts}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["idx", "pred"] + [f"l{c}" for c in range(6)])
            for i in sorted(rows):
                w.writerow([i, rows[i][0]] + [f"{x:.9g}" for x in rows[i][1]])
    (P / f"logs/{ten}_{'-'.join(a.mo_hinh)}_{N}_{ts}.txt" if a.tat_fma else P / f"logs/renode_{N}_{ts}.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    sys.exit(not ok)


if __name__ == "__main__":
    main()
