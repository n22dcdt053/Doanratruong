# Mô phỏng STM32H747 bằng Renode

Chạy Mamba (huấn luyện lại) và MLP trên lõi Cortex-M7 mô phỏng, so nhãn và 6 logits với bản C trên PC.
**Kết quả là mô phỏng chức năng, không phải số đo trên bo.** Không dùng cho thời gian, năng lượng.

## Chuẩn bị (laptop này đã có đủ)
- Renode 1.17.1 portable, giải nén ở `D:\QBA\renode_portable\` (nguồn: https://github.com/renode/renode/releases/tag/v1.17.1).
- Trình biên dịch ARM của PlatformIO (có sẵn sau khi build `firmware/har-portenta-h7`).
- `firmware/host/logs/uci_test.f32`.

## Chạy
Từ thư mục `firmware/har-stm32h7-renode`:

    py -3 chay_mo_phong.py                              # 20 mẫu, dưới 1 phút
    py -3 chay_mo_phong.py --mau 2947 --tien-trinh 4    # đủ tập kiểm tra, khoảng 2-3 phút
    py -3 chay_mo_phong.py --mau 2947 --tat-fma         # biên dịch với -ffp-contract=off
    py -3 dem_lenh.py                                   # đếm số lệnh mỗi suy luận

Kết quả nằm trong `logs/`: tệp `.txt` là tóm tắt, tệp `.csv` là nhãn và logits từng mẫu.

## Nguyên nhân sai số logit
Bản mặc định dùng lệnh nhân-cộng gộp (FMA), làm tròn một lần, nên Mamba lệch tối đa 2,446e-4 so với bản C trên PC
(vượt ngưỡng đề xuất 1e-4 ở 25/2.947 mẫu, không đổi nhãn). Với `--tat-fma`, cả 17.682 logit của mỗi mô hình trùng từng bit.

## Ước tính, không phải số đo
`dem_lenh.py` chỉ đếm lệnh; Renode không mô phỏng số chu kỳ. Thời gian và năng lượng suy ra từ số lệnh là ước tính.

## Khác gì firmware Portenta
Renode không có mô tả bo Portenta và firmware Arduino in qua USB, nên ở đây dùng chương trình tối giản
in qua USART1. Mã mô hình và trọng số là cùng tệp; cờ CPU, FPU và `-Os` giống bản Portenta.
Vì vậy Flash/RAM lấy từ `har-portenta-h7`, không lấy từ đây. Mẫu thử nạp vào vùng nhớ ngoài 0x60000000.
