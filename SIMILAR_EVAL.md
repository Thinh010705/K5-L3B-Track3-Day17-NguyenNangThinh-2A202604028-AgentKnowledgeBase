# Phụ lục: đánh giá cạnh `SIMILAR_TO`

Dữ liệu đi kèm [REPORT.md](REPORT.md), mục 9. Đồ thị mặc định dùng cho benchmark chính không chứa cạnh `SIMILAR_TO`.

- Jaccard tập trang: 134 cặp cùng loại, mỗi thực thể xuất hiện trên ít nhất 3 trang, ngưỡng 0,5.
- Cosine mô tả: model `text-embedding-3-small`, ngưỡng 0.7, 95 node đủ điều kiện, 29 cặp; giao với Jaccard: 18 cặp.
- Lấy mẫu ngẫu nhiên 20 cặp mỗi cách, seed 17. Quy tắc gán nhãn: same function at the same/different scope, or a clear alias; mere co-occurrence or a caller/object relation is false.
- Nhãn `Đúng`/`Sai` được gán thủ công; đây là đánh giá theo mẫu nhỏ, không đại diện chắc chắn cho mọi cạnh.

## Mẫu Jaccard: 2/20 đúng

| # | Cặp node | Điểm | Nhãn |
|---:|---|---:|---|
| 1 | `sym:TimeBar` ↔ `sym:TimeBar.on` | 0.500 | Sai |
| 2 | `sym:Chart.viewOptions` ↔ `sym:TimeBar.range` | 0.500 | Sai |
| 3 | `sym:Chart.ping` ↔ `sym:Combo.combine` | 0.500 | Sai |
| 4 | `sym:Chart.show` ↔ `sym:Combo.close` | 0.600 | Sai |
| 5 | `sym:Chart.ping` ↔ `sym:Chart.serialize` | 0.600 | Sai |
| 6 | `sym:Chart.filter` ↔ `sym:Chart.serialize` | 0.570 | Sai |
| 7 | `sym:Chart.options` ↔ `sym:Chart.setItem` | 0.500 | Sai |
| 8 | `sym:Chart.arrange` ↔ `sym:Combo.transfer` | 1.000 | Sai |
| 9 | `sym:Chart.animateProperties` ↔ `sym:Chart.ping` | 0.500 | Sai |
| 10 | `sym:Chart.merge` ↔ `sym:Chart.viewOptions` | 0.500 | Sai |
| 11 | `sym:Chart.viewCoordinates` ↔ `sym:Chart.worldCoordinates` | 1.000 | Đúng |
| 12 | `sym:ChartEvents` ↔ `sym:TimeBarEvents` | 0.800 | Đúng |
| 13 | `sym:Chart.merge` ↔ `sym:Combo.arrange` | 0.500 | Sai |
| 14 | `sym:Graph` ↔ `sym:GraphNexus.getGraphEngine` | 0.600 | Sai |
| 15 | `sym:Chart.serialize` ↔ `sym:Graph` | 0.500 | Sai |
| 16 | `sym:Chart.viewOptions` ↔ `sym:Combo.open` | 0.500 | Sai |
| 17 | `sym:Chart.each` ↔ `sym:Chart.show` | 0.600 | Sai |
| 18 | `sym:Chart.animateProperties` ↔ `sym:Map` | 0.500 | Sai |
| 19 | `sym:Chart.graph` ↔ `sym:Graph` | 0.500 | Sai |
| 20 | `sym:Chart.each` ↔ `sym:Combo.combine` | 0.500 | Sai |

## Mẫu Cosine: 7/20 đúng

| # | Cặp node | Điểm | Nhãn |
|---:|---|---:|---|
| 1 | `ent:onready` ↔ `ent:ready` | 0.701 | Đúng |
| 2 | `ent:graph nexus` ↔ `ent:nexus timeline` | 0.715 | Sai |
| 3 | `sym:Chart.each` ↔ `sym:Chart.filter` | 0.745 | Sai |
| 4 | `sym:Chart.animateProperties` ↔ `sym:Chart.setItem` | 0.702 | Sai |
| 5 | `sym:Graph` ↔ `sym:GraphNexus.getGraphEngine` | 0.716 | Sai |
| 6 | `sym:Combo.arrange` ↔ `sym:Combo.transfer` | 0.929 | Sai |
| 7 | `ent:graph nexus` ↔ `ent:graph-nexus` | 0.834 | Đúng |
| 8 | `sym:Graph` ↔ `sym:GraphNexus.create` | 0.705 | Sai |
| 9 | `sym:Combo.arrange` ↔ `sym:Combo.close` | 0.946 | Sai |
| 10 | `sym:Combo.arrange` ↔ `sym:Combo.open` | 0.950 | Sai |
| 11 | `sym:Chart.graph` ↔ `sym:Graph` | 0.885 | Sai |
| 12 | `ent:graph nexus` ↔ `ent:graphnexus` | 0.787 | Đúng |
| 13 | `ent:graph-nexus` ↔ `ent:nexus` | 0.740 | Đúng |
| 14 | `ent:click` ↔ `ent:ready` | 0.765 | Sai |
| 15 | `sym:Chart.arrange` ↔ `sym:Combo.arrange` | 0.702 | Đúng |
| 16 | `ent:graph nexus` ↔ `ent:nexus` | 0.740 | Đúng |
| 17 | `sym:Chart.animateProperties` ↔ `sym:Combo.combine` | 0.751 | Sai |
| 18 | `ent:graph-nexus` ↔ `ent:graphnexus` | 0.781 | Đúng |
| 19 | `sym:Chart.arrange` ↔ `sym:Chart.hide` | 0.711 | Sai |
| 20 | `sym:Chart.load` ↔ `sym:Chart.zoom` | 0.894 | Sai |

## Chạy lại graph và hybrid với cạnh Jaccard

Điểm là 0 / 0,5 / 1 theo cùng cách chấm của benchmark. Mỗi hàng ghi điểm baseline → có cạnh `SIMILAR_TO`; recall giữ nguyên trên cả 14 lượt hệ thống–câu hỏi.

| Câu | Loại | Graph | Hybrid |
|---|---|---:|---:|
| q06 | multi_hop | 1.0 → 1.0 | 1.0 → 1.0 |
| q09 | cross_component | 1.0 → 1.0 | 1.0 → 1.0 |
| q10 | cross_component | 1.0 → 1.0 | 1.0 → 1.0 |
| q14 | cross_component | 0.5 → 0.5 | 0.5 → 0.5 |
| q17 | multi_hop | 1.0 → 1.0 | 1.0 → 1.0 |
| q18 | multi_hop | 1.0 → 1.0 | 0.5 → 0.5 |
| q23 | multi_hop | 1.0 → 1.0 | 1.0 → 1.0 |

Tổng điểm trên 7 câu: graph 6,5/7 → 6,5/7; hybrid 6/7 → 6/7.

## Bộ lọc tên API sau Jaccard

Chạy `python -m kb.graph_build --similar-filtered` để giữ ứng viên Jaccard có tên API tương thích. Bộ lọc chỉ chọn Symbol: cùng tên phương thức ở hai đối tượng; hoặc cùng đối tượng, tên phương thức nhiều từ có cùng từ cuối; hoặc hai tên kiểu nhiều từ có cùng từ cuối. Chế độ `--similar` vẫn tạo 134 cặp Jaccard ban đầu để so sánh.

| Cặp được giữ | Jaccard | Nhãn | Lý do từ tài liệu |
|---|---:|---|---|
| `Chart.arrange` ↔ `Combo.arrange` | 1,00 | Đúng | Cùng sắp xếp mục, ở chart và combo. |
| `Chart.on` ↔ `TimeBar.on` | 0,50 | Đúng | Cùng đăng ký trình xử lý sự kiện. |
| `Chart.options` ↔ `Map.options` | 0,50 | Đúng | Cùng mẫu getter/setter cấu hình, ở chart và map. |
| `Chart.viewCoordinates` ↔ `Chart.worldCoordinates` | 1,00 | Đúng | Cùng nhóm chuyển đổi hệ tọa độ, theo hai chiều. |
| `ChartEvents` ↔ `TimeBarEvents` | 0,80 | Đúng | Hai kiểu tập sự kiện cho hai thành phần. |

Nhãn được đối chiếu với [chữ ký API](data/raw/graph-nexus-api-signatures.md) và [hướng dẫn sự kiện](data/raw/graph-nexus-basics-events-basics.md). Còn 5/134 cặp (10 cạnh hai chiều); 5/5 được gán đúng theo tiêu chí cùng chức năng hoặc cùng nhóm chức năng. Đây là **kiểm tra toàn bộ tập được lọc, không phải mẫu ngẫu nhiên độc lập**. Quy tắc lọc được chọn sau khi xem mẫu Jaccard cũ nên kết quả có thể lạc quan, và việc giảm số cạnh có thể làm giảm recall của những quan hệ tương tự đúng. Trong mẫu Jaccard cũ, cả 2 cặp được gán đúng đều còn lại.

Chạy lại graph/hybrid trên 7 câu `multi_hop` + `cross_component` bằng đồ thị có 5 cặp đã lọc: graph vẫn 6,5/7, hybrid vẫn 6/7; mọi câu trả lời, gold-page recall và danh sách trang đều giống baseline. Kết quả lưu cục bộ trong `out/filtered_similar_bench.json` (tệp thí nghiệm được `.gitignore` bỏ qua). Bước tiếp theo để ước lượng chất lượng tổng quát là gán nhãn trên các tài liệu hoặc cặp chưa dùng khi thiết kế bộ lọc.
