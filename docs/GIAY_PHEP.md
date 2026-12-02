# Giấy phép công cụ, mô hình, font (kiểm 01/12/2026)

Mục đích dùng: thương mại (video bán hàng của shop). Chỉ giữ thứ được phép dùng thương mại.

| Thành phần | Nguồn | Giấy phép | Thương mại | Ghi chú |
|---|---|---|---|---|
| PhoWhisper-large (bản CT2) | huggingface.co/kiendt/PhoWhisper-large-ct2 | MIT (bản chuyển đổi); gốc vinai/PhoWhisper-large: BSD-3-Clause | ✅ | 3,09 GB |
| EraX-WoW-Turbo V1.1 (CT2) | huggingface.co/erax-ai/EraX-WoW-Turbo-V1.1-CT2 | MIT | ✅ | 1,62 GB |
| Whisper large-v3-turbo (CT2) | huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo (bí danh `large-v3-turbo` của faster-whisper) | MIT | ✅ | 1,62 GB |
| MediaPipe `blaze_face_short_range.tflite` | storage.googleapis.com/mediapipe-models | Apache-2.0 | ✅ | |
| DeepFilterNet `deep-filter` 0.5.6 (Windows) | github.com/Rikorose/DeepFilterNet/releases/tag/v0.5.6 | MIT / Apache-2.0 | ✅ | |
| RNNoise `std.rnnn` (cho FFmpeg `arnndn`) | github.com/richardpl/arnndn-models | Mô hình gốc của Xiph RNNoise — BSD-3-Clause | ✅ | Kho chứa không ghi giấy phép; README nói `std.rnnn` là mô hình đi kèm bản gốc Xiph RNNoise |
| `tokenizer.json` cho PhoWhisper-large | huggingface.co/vinai/PhoWhisper-large | BSD-3-Clause | ✅ | Bản CT2 thiếu tệp này; EraX dùng chung `tokenizer.json` của large-v3-turbo (từ vựng giống hệt, 51866) |
| Be Vietnam Pro, Montserrat, Inter, Roboto, Nunito, Lexend, Oswald | github.com/google/fonts (thư mục `ofl/`) | SIL Open Font License 1.1 (`assets/GIAY_PHEP_FONT_OFL.txt`) | ✅ | Bản biến thiên được tách thành bản tĩnh Bold/ExtraBold/Black bằng fontTools (OFL cho phép); 19 tệp, đều đủ dấu tiếng Việt |
| Gói Python (faster-whisper, CTranslate2, mediapipe, opencv-contrib-python, scenedetect, rapidocr, onnxruntime, numpy, pillow, pydantic, fonttools, scikit-learn, jiwer, pytest, huggingface_hub) | PyPI | MIT / BSD / Apache-2.0 | ✅ | |
| FFmpeg 9.0.2 bản full (gyan.dev) | đã có trên máy | GPL (bản full) | ✅ dùng như công cụ ngoài | Chỉ gọi lệnh, không phân phối kèm |

Nhạc nền và SFX: chỉ dùng tệp chủ dự án tự bỏ vào `assets/music/`, `assets/sfx/` và tự chịu trách nhiệm bản quyền.
