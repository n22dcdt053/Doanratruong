"""Dem so lenh Cortex-M7 cua mot lan suy luan bang Renode: (chay co suy luan - chay khong suy luan) / so mau.

  py -3 dem_lenh.py

So lenh la dau vao cho phep UOC TINH thoi gian va nang luong. Day khong phai so do tren bo.
"""
import datetime, re, socket, subprocess, tempfile, time, pathlib
from concurrent.futures import ThreadPoolExecutor
import chay_mo_phong as C


def dem(m, co, n, cong):
    out = pathlib.Path(tempfile.mkdtemp(prefix="dem_lenh_"))
    elf = C.build(m, out, [f"-DDEM_LENH={co}"])
    p, _, port = C.start(elf, C.F32.read_bytes()[:n * C.ROW], n, 0, out, cong)
    s, het = None, time.time() + 90
    try:
        while time.time() < het:
            try:
                s = s or socket.create_connection(("127.0.0.1", port), 2)
                s.settimeout(3)
                s.sendall(b"sysbus ReadDoubleWord 0x60700004\n")
                time.sleep(0.7)
                x = s.recv(65536)
                if b"0x00000002" in x:
                    break
                if b"0x00000001" in x:
                    s.sendall(b"cpu ExecutedInstructions\n")
                    time.sleep(1.5)
                    return int(re.findall(rb"0x[0-9A-Fa-f]{16}", s.recv(65536))[-1], 16)
            except OSError:  # chua mo cong hoac chua kip tra loi: giu ket noi, hoi lai
                time.sleep(0.7)
        raise SystemExit(f"LOI: {m} khong xong")
    finally:
        p.kill()


ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
L = [f"So lenh Cortex-M7 moi suy luan, dem bang Renode 1.17.1 (STM32H747, -Os) | {ts}",
     "Dau vao cho phep UOC TINH, khong phai so do tren bo."]
V = [(m, co, n) for m in ("mamba", "mlp") for co in (1, 0) for n in (10, 20)]
with ThreadPoolExecutor(4) as ex:
    R = dict(zip(V, ex.map(lambda t: dem(*t[1], 42230 + 10 * t[0]), enumerate(V))))
for m in ("mamba", "mlp"):
    x = [(R[m, 1, n] - R[m, 0, n]) / n for n in (10, 20)]
    L.append(f"[{m}] 10 mau: {x[0]:.0f} lenh/suy luan | 20 mau: {x[1]:.0f} lenh/suy luan | khung (khong suy luan), 20 mau: {R[m, 0, 20]}")
(C.P / f"logs/dem_lenh_{ts}.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
