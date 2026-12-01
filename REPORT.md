# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** Nguyễn Năng Thịnh · **MSSV:** 2A202604028 · **Provider / model:** `LLM_PROVIDER=openai`, `MODEL_STRONG=gpt-6-luna`, `MODEL_FAST=gpt-6-luna`

## 0. Đọc repo (mục 0.1)

1. Vì sao benchmark công bằng giữa các hệ thống? Token của các thread song song được cộng vào đâu?
- Sáu hệ thống dùng chung `llm.chat()` và cùng cấu hình model cho từng tier (`strong`/`fast`); benchmark đo riêng từng câu. `Usage` giữ số lời gọi và token theo thread. Khi `llm.imap()` chạy song song, `_merge()` cộng số liệu của thread con vào bộ đếm của thread gọi, nên các lời gọi bên trong một lượt vẫn được tính.
2. Metadata của một trang trong `data/raw/`; `prev/next`, `links`, `symbols` dùng ở phần nào?
- `load_pages()` đọc mỗi trang thành các trường `slug`, `url`, `title`, `section`, `prev`, `next`, `links`, `symbols` và `markdown`. `prev/next` và `links` chỉ ra các trang liên quan để agent đi theo hoặc graph tạo cạnh; `symbols` cho biết các API xuất hiện trên trang để tạo thực thể và cạnh trong knowledge graph.
3. Các loại câu hỏi trong `questions.json`; loại nào bạn đoán flat RAG sẽ thua (ghi lại để đối chiếu ở mục 7)?
Bộ câu hỏi có các loại `single_hop`, `multi_hop`, `cross_component`, `aggregation`, `conflict` và `unanswerable`. Dự đoán trước khi chạy: flat RAG dễ gặp khó ở các câu cần kết hợp bằng chứng từ nhiều trang (`multi_hop`, `cross_component`) hoặc nhận ra các nguồn mâu thuẫn (`conflict`), vì nó chỉ lấy các chunk xếp hạng cao rồi trả lời một lần. Cần đối chiếu dự đoán này với kết quả ở mục 7.

## 1. Khám phá corpus

| Section | Số trang |
|---|---|
| about | 5 |
| basics | 8 |
| best-practices | 7 |
| examples | 13 |
| features | 12 |
| graph-nexus | 3 |
| installing | 10 |
| integrations | 6 |
| site | 1 |
| timeline-js | 24 |
| timeline-react | 21 |

Trang dài nhất: `graph-nexus-timeline-js-api` (41.246 ký tự) · Trang ngắn nhất: `examples-teammessages` (105 ký tự) · Số cặp gần trùng: 16 (Jaccard shingle 5 từ ≥ 0,5, chỉ so khác section) · Top symbol: `Chart.load` (12 trang), `Chart.layout` (10), `Chart.foreground` (8), `Chart.merge`, `Graph.neighbours`, `Chart.options`, `Chart.setProperties`, `Chart.expand` (mỗi symbol 6 trang).

Corpus có 110 trang, trong đó 16 cặp gần trùng giữa các section (đặc biệt `timeline-js` và `timeline-react`), nên các chunk giống nhau có thể cùng chiếm vị trí trong top-k và đẩy mất nguồn cần thiết. Thông tin về một API cũng rải trên nhiều trang: riêng `Chart.load` xuất hiện ở 12 trang, khiến câu hỏi cần kết hợp nhiều nguồn khó được giải quyết bằng một chunk đơn lẻ. Hai trang `graph-nexus-features-pdf-export` và `graph-nexus-about-security` còn mâu thuẫn về việc PDF export có cần PDFKit hay không; nếu chỉ lấy một trong hai, câu trả lời dễ bỏ sót mâu thuẫn.

## 2. Chunking, BM25, flat RAG

| Câu hỏi | Gold page | `fixed` top-6 có gold? | `heading` top-6 có gold? |
|---|---|---|---|
| q01 | `graph-nexus-integrations-webgl` | 1/1 | 1/1 |
| q04 | `graph-nexus-basics-combos`, `graph-nexus-basics-layout-basics` | 2/2 | 2/2 |
| q09 | `graph-nexus-basics-map-mode`, `graph-nexus-basics-combos` | 1/2 | 1/2 |
| q10 | `graph-nexus-features-3d-view`, `graph-nexus-basics-map-mode` | 1/2 | 1/2 |
| q11 | `graph-nexus-features-pdf-export`, `graph-nexus-about-security`, `graph-nexus-integrations-third-party-libraries` | 2/3 | 3/3 |

Trên 23 câu có gold page, `heading` tốt hơn `fixed` ở q11 (3/3 so với 2/3); 22 câu còn lại hòa theo recall top-6. Breadcrumb đưa tên trang và đường dẫn heading vào mỗi chunk, giúp BM25 khớp từ của câu hỏi ngay cả khi đoạn thân ngắn hoặc dùng đại từ. Tokenizer tách `camelCase` và tên API có dấu chấm để `webGLSupport` vẫn khớp truy vấn chứa “WebGL support”.

## 3. Agentic loop

| Câu | Số bước | Chuỗi hành động | Dừng vì |
|---|---|---|---|
| q01 | 1 | `answer` | Judge thấy đủ bằng chứng WebGL ngay sau search đầu tiên |
| Câu thử ngoài benchmark: “Starting from the Chart Export page, follow its documentation links …” | 2 | `follow_links(graph-nexus) → answer` | Tìm thấy trang PDF Export được liên kết |
| q07 | 2 | `open_page → answer` | Cần mở thêm trang centrality để đủ các phép đo |
| q24 | 2 | `search → search` | Hết bằng chứng mới; `sufficient=False`, generator từ chối |

Không câu nào trong 25 câu benchmark chọn `follow_links`; câu thử ngoài benchmark ở bảng là kiểm tra riêng cho hành động này. Trung bình agentic dùng 2,4 lời gọi/câu và 2.130/90 token vào/ra, so với flat 1 lời gọi và 999/49 token: thêm 1,4 lời gọi, 1.131 token vào và 41 token ra; latency 3,08 giây so với 1,52 giây.

## 4. Compiled wiki

- Dòng tìm được: `CONFLICT: PDF chart export requires importing PDFKit and optionally SVG-to-PDFKit as third-party plugins [graph-nexus-about-security] vs the PDF writer is built into Nexus and PDF export needs no extra dependency, import, or script tag [graph-nexus-features-pdf-export].` Kiểm tra trang gốc: `about-security` ghi rõ cần PDFKit ở dòng 27, còn `features-pdf-export` ghi “None” ở mục Dependencies (dòng 20). Đây là mâu thuẫn thật giữa hai trang; không thể tự chọn một phía.
- Chi phí index wiki (`out/index_costs.json`): 132 lời gọi, 201.750 token vào / 50.748 token ra; chi phí quy đổi theo giá Luna là $0,0455. Wiki tạo 22 chủ đề và ghi nhận 16 dòng `CONFLICT:`, nhưng không phải dòng nào cũng là mâu thuẫn thật.

## 5. Knowledge graph

| Loại node / quan hệ | Số lượng | Lớp |
|---|---|---|
| `Page` / `Symbol` / `Section` / `Object` | 110 / 266 / 11 / 11 | deterministic |
| Entity (`Feature`, `Option`, `Value`, `Method`, `Component`, `Library`, `Event`, `Mode`) | 641 | LLM |
| `IN_SECTION`, `NEXT`, `LINKS_TO`, `MENTIONS`, `MEMBER_OF` | 1.242 cạnh | deterministic |
| 8 loại quan hệ ontology | 760 cạnh | LLM |
| `MENTIONED_IN` / `RELATED` | 1.060 / 560 cạnh | derived |

- Từ 765 triple model đề xuất, 5 (0,65%) bị loại vì sai/thiếu ontology; 0 (0%) bị loại vì evidence không khớp. Graph cuối có 1.039 node và 3.622 cạnh.
- Triple hữu ích: `map mode -[INCOMPATIBLE_WITH]-> 3D view` (q10); `PDF export -[REQUIRES]-> PDFKit` từ `about-security` (một phía của q11); `Rectangular combos -[DEFAULT_IS]-> grid` (q04).
- Triple sai lọt bộ lọc: `Layouts inside open combos -[DEFAULT_IS]-> lens` từ `basics-combos`. Evidence chỉ nói có nhiều lựa chọn layout; mặc định `lens` chỉ áp dụng cho combo tròn, còn combo chữ nhật mặc định `grid`. Bộ lọc xác thực câu trích xuất hiện trong trang, nhưng không kiểm tra nó có chứng minh đúng quan hệ hay không.

## 6. GraphRAG

- q11: GraphRAG chọn `graph-nexus-integrations-third-party-libraries`, `graph-nexus-about-security`, `graph-nexus-basics-architecture`, `graph-nexus-features-pdf-export`, `graph-nexus-features-chart-export`, `graph-nexus`. Flat top-6 gồm cùng sáu trang nhưng khác thứ tự. Cả hai đạt recall 100% mà câu trả lời chỉ được 0,5: có nguồn chưa đủ để model nêu mâu thuẫn.
- Với hub cut-off, subgraph q11 có 134 node / 309 cạnh; bỏ ngưỡng thì thành 318 node / 837 cạnh. Chạy lại generator khi bỏ ngưỡng vẫn chỉ đạt 0,5: câu trả lời chọn phía “cần PDFKit” và bỏ qua mâu thuẫn.

## 7. Benchmark

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| closed_book | 32% | 0% | 1,70 | 1,0 | 51 / 37 | 0,0000 | 0 |
| flat | 94% | 93% | 1,52 | 1,0 | 999 / 49 | 0,0001 | 0 |
| agentic | 96% | 92% | 3,08 | 2,4 | 2.130 / 90 | 0,0003 | 0 |
| wiki | 80% | 98% | 1,45 | 1,0 | 1.996 / 44 | 0,0002 | 0 |
| graph | 88% | 98% | 1,42 | 1,0 | 2.502 / 46 | 0,0003 | 0 |
| hybrid | 86% | 98% | 1,43 | 1,0 | 2.511 / 45 | 0,0003 | 0 |

1. Theo loại câu: agentic thắng `aggregation` (100%) và `single_hop` (100%); wiki thắng `conflict` nhờ q11 (1,0 so với 0,5 của các hệ có retrieval khác); flat/agentic cùng đạt 100% ở `cross_component`, flat/wiki/graph cùng đạt 100% ở `multi_hop`, và flat/agentic/graph/hybrid cùng đạt 100% ở `unanswerable`. q07 minh họa lợi ích mở thêm trang: flat 0,5, agentic 1,0. Tuy nhiên mỗi nhóm chỉ có 1–13 câu.
2. Recall không đủ giải thích accuracy: graph q03 có recall 100% nhưng trả lời “The documentation does not cover this” (điểm 0); q11 của flat/graph cũng có recall 100% nhưng chỉ đạt 0,5 vì không nêu mâu thuẫn.
3. So với flat, wiki tốn $0,0455 để index và $0,000221/câu so với $0,000124/câu; graph tốn $0,0392 để index và $0,000273/câu. Cả chi phí ban đầu lẫn chi phí mỗi câu đều cao hơn flat, nên **không có điểm hòa vốn**. Nếu so wiki với agentic, tiết kiệm khoảng $0,000037/câu, cần khoảng 1.241 câu để bù $0,0455, nhưng accuracy wiki thấp hơn 16 điểm %.
4. Kiểm tra tay 5 cặp câu–hệ thống (flat q01/q07, wiki q11/q25, graph q03): đồng ý với judge 4/5. Ở wiki q25, judge cho 0,5 dù câu trả lời đưa chỉ dẫn Svelte không được tài liệu xác nhận; mình đánh giá 0. Judge cùng họ model với generator có thể ưu tiên lối diễn đạt quen thuộc hoặc câu dài, nên điểm không phải ground truth độc lập.
5. Bootstrap ghép cặp 1.000 lần trên 25 câu: chênh lệch agentic − flat = +2 điểm % với khoảng tin cậy 95% từ −4 đến +10 điểm %. Khoảng chứa 0, nên chưa đủ bằng chứng agentic tốt hơn flat. Wiki − flat = −14 điểm % (CI −30 đến 0); graph − flat = −6 điểm % (CI −16 đến +2).

Giới hạn: chỉ 25 câu, một lần chạy mỗi hệ; judge và generator đều dùng `gpt-6-luna`. Giá là giá niêm yết $0,10/$0,50 mỗi triệu token vào/ra, không phải hóa đơn thực tế. Bảng không tính chi phí judge; 141 lượt judge thêm khoảng $0,0067 theo cùng đơn giá. Tổng quy đổi index + benchmark + judge khoảng $0,121.

## 8. Khuyến nghị

Với bộ tài liệu SDK tương tự, tôi sẽ bắt đầu bằng flat RAG: đạt 94% trên 25 câu, nhanh hơn agentic và có chi phí truy vấn thấp nhất trong các hệ retrieval. Tôi sẽ bật agentic cho câu hỏi cần tổng hợp nhiều phần, vì nhóm `aggregation` đạt 100% so với 75% của flat, nhưng chênh lệch tổng thể +2 điểm % chưa chắc chắn theo bootstrap. Wiki hữu ích khi cần rà soát mâu thuẫn (q11), song accuracy tổng thể chỉ 80% và tốn chi phí index; graph/hybrid cũng chưa cho thấy lợi ích đủ bù chi phí trên bộ câu hỏi này. Trước khi áp dụng rộng hơn, tôi sẽ thử thêm câu hỏi thật và kiểm tra tay một phần kết quả chấm.

## 9. Mở rộng — `SIMILAR_TO`

Jaccard tập trang ≥ 0,5 với ít nhất 3 trang mỗi thực thể tạo 134 cặp cùng loại (268 cạnh). Lấy mẫu ngẫu nhiên 20 cặp (seed 17), tự gán đúng khi hai tên là alias hoặc API có cùng chức năng: 2/20 đúng (10%). Ví dụ `Chart.arrange ~ Combo.transfer` có Jaccard 1,0 nhưng chức năng khác. Cosine của mô tả 95 thực thể bằng `text-embedding-3-small` (ngưỡng 0,70) tạo 29 cặp, trùng 18 cặp với Jaccard; mẫu 20 cặp đạt 7/20 (35%), vẫn có nhiễu như `Chart.load ~ Chart.zoom`. Trên 7 câu `multi_hop` + `cross_component`, điểm graph giữ 6,5/7 và hybrid giữ 6/7 sau khi thêm cạnh; recall cũng không đổi. Vì precision thấp và không cải thiện câu trả lời, `SIMILAR_TO` chỉ dùng để mở rộng đường đi, không đưa vào facts làm bằng chứng. Toàn bộ 40 cặp mẫu, nhãn thủ công và điểm từng câu thử lại nằm trong [phụ lục SIMILAR_EVAL.md](SIMILAR_EVAL.md).

Thử bộ lọc tên API sau Jaccard: chỉ giữ cùng tên phương thức ở các đối tượng khác nhau, cùng nhóm phương thức trên một đối tượng, hoặc cùng loại tên sự kiện. Còn 5/134 cặp; kiểm tra chữ ký API và gán nhãn cả 5 cặp là tương tự. Đây là đánh giá thăm dò trên chính các cặp đã dùng để chọn quy tắc lọc, **không phải precision trên mẫu kiểm tra độc lập**; số cạnh giảm mạnh nên có thể bỏ sót cặp đúng. Chạy lại graph/hybrid trên 7 câu vẫn đạt 6,5/7 và 6/7, cùng recall và câu trả lời như baseline. Mã hỗ trợ `python -m kb.graph_build --similar-filtered`; mẫu và lý do gán nhãn ở phụ lục.
