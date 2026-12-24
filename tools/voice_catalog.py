"""Định dạng chung và chuẩn hoá chất giọng theo chủ đề cho data/voices.json."""
import json
import re
import unicodedata
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "voices.json"
LANG_MAP = {
    row["code"]: row["name"]
    for row in json.loads(CATALOG_PATH.with_name("languages.json").read_text(encoding="utf-8"))
}

FIELDS = (
    "id", "name", "language", "audio", "duration", "sizeKb", "script", "source",
    "saydiId", "gender", "age", "accent", "locale", "category", "useCase", "tone", "description",
)

SUMMARY_FIELDS = (
    "id", "name", "language", "audio", "duration", "source", "gender", "useCase", "tone",
)

CANONICAL_USE_CASES = (
    "news_history",
    "mindset_story",
    "tech_finance_edu",
    "viral_entertainment",
    "character_acting",
    "conversational",
    "child_novelty",
)

USE_CASE_DESC_VI = {
    "news_history": "thời sự, điều tra, quân sự và lịch sử",
    "mindset_story": "tâm lý, chữa lành, sách nói và kể chuyện",
    "tech_finance_edu": "công nghệ, tài chính, khoa học và thuyết minh kiến thức",
    "viral_entertainment": "giải trí, thể thao, review và nội dung viral",
    "character_acting": "lồng tiếng nhân vật, đối thoại phim và hoạt hình",
    "conversational": "trò chuyện đời thường, podcast và đối thoại tự nhiên",
    "child_novelty": "kể chuyện thiếu nhi và nhân vật cách điệu đặc biệt",
}

USE_CASE_DESC_EN = {
    "news_history": "news broadcasts, investigative documentaries, and historical narration",
    "mindset_story": "audiobooks, psychology, mindfulness, healing, and calm storytelling",
    "tech_finance_edu": "technology, finance, science explainers, and educational narration",
    "viral_entertainment": "social media reels, reviews, sports commentary, and upbeat promos",
    "character_acting": "character acting, film dubbing, animation, and dramatic dialogue",
    "conversational": "natural everyday conversation, podcasts, and casual narration",
    "child_novelty": "children's content, seasonal characters, and stylized novelty roles",
}

DEFAULT_TONE_BY_USE_CASE = {
    "news_history": ("trầm vững, đĩnh đạc, rõ nét", "deep, steady, authoritative"),
    "mindset_story": ("ấm áp, điềm tĩnh, truyền cảm", "warm, calm, soothing"),
    "tech_finance_edu": ("rõ ràng, mạch lạc, chuẩn mực", "clear, articulate, balanced"),
    "viral_entertainment": ("năng động, cuốn hút, bắt tai", "energetic, lively, engaging"),
    "character_acting": ("biểu cảm, linh hoạt, giàu sắc thái", "expressive, dynamic, vivid"),
    "conversational": ("tự nhiên, gần gũi, dễ nghe", "natural, friendly, smooth"),
    "child_novelty": ("sinh động, tươi vui, cách điệu", "playful, animated, stylized"),
}

# Hồ sơ chuẩn hoá thủ công (đã kiểm chứng âm học F0 & kịch bản mẫu) cho bộ giọng Việt gốc & giọng đặc thù.
CURATED_VOICES: dict[str, tuple[str, str, str, str]] = {
    "tieng-viet--adam": ("male", "viral_entertainment", "trầm cuốn, hài hước, bắt trend", "Giọng nam trầm cuốn hút, phong cách giao lưu hài hước, bắt tai cho video TikTok, Shorts và giải trí viral."),
    "tieng-viet--zmai-adam": ("male", "viral_entertainment", "trầm ấm, bắt tai, viral", "Giọng nam Adam trầm rõ, giàu sức hút cho video giải trí, review và kể chuyện mạng xã hội."),
    "tieng-viet--zmai-adam-thao-mai-viet-nam": ("male", "viral_entertainment", "mềm mỏng, hài hước, duyên dáng", "Giọng nam biến tấu thảo mai duyên dáng, hợp tiểu phẩm hài, review vui và nội dung viral."),
    "tieng-viet--antoni": ("male", "news_history", "trầm sâu, kịch tính, bí ẩn", "Giọng nam trầm sâu giàu kịch tính, rất hợp video điều tra, khám phá bí ẩn, khảo cổ và lịch sử."),
    "tieng-viet--ban-mai": ("female", "mindset_story", "dịu dàng, ấm áp, truyền cảm", "Giọng nữ dịu dàng truyền cảm, nhịp đọc khoan thai phù hợp kể chuyện cổ tích, sách nói và tản văn chữa lành."),
    "tieng-viet--blv-bun-cha": ("male", "viral_entertainment", "máu lửa, sôi nổi, bình luận", "Giọng nam bình luận viên sôi nổi, tốc độ nhanh giàu năng lượng cho thể thao, bóng đá và clip giải trí."),
    "tieng-viet--binh-luan-bong-da": ("male", "viral_entertainment", "rõ nét, sôi động, thể thao", "Giọng nam bình luận bóng đá mạch lạc, giàu nhịp điệu cho phân tích chiến thuật thể thao và tin tức giải đấu."),
    "tieng-viet--binh-luan-quan-su": ("male", "news_history", "trầm đanh, bản lĩnh, phân tích", "Giọng nam trầm đanh đĩnh đạc, chuyên phân tích quân sự, địa chính trị, chiến sử và hồ sơ điều tra."),
    "tieng-viet--bao-trung": ("male", "news_history", "chuẩn mực, đĩnh đạc, phát thanh", "Giọng nam phát thanh viên chuẩn mực, rõ chữ và uy tín cho bản tin thời sự, phóng sự và tổng hợp tin tức."),
    "tieng-viet--capcut-nam": ("male", "viral_entertainment", "rõ ràng, tự nhiên, review", "Giọng nam phổ thông rõ chữ, nhịp đọc gọn gàng phù hợp review phim, tóm tắt video và thuyết minh ngắn."),
    "tieng-viet--capcut-nu-1": ("female", "viral_entertainment", "sáng rõ, hoạt ngôn, review", "Giọng nữ sáng rõ, nhịp đọc linh hoạt phù hợp review phim, tổng hợp tin giải trí và Shorts/TikTok."),
    "tieng-viet--capcut-nu-2": ("female", "viral_entertainment", "tươi sáng, mạch lạc, review", "Giọng nữ tươi sáng dễ nghe, đọc mượt cho video review, hướng dẫn nhanh và nội dung mạng xã hội."),
    "tieng-viet--chau-tinh-tri": ("male", "character_acting", "hài hước, biểu cảm, lồng tiếng", "Giọng nam phong cách lồng tiếng phim Châu Tinh Trì đặc trưng, giàu sắc thái châm biếm cho phim hài và tiểu phẩm."),
    "tieng-viet--ngo-man-dat": ("male", "character_acting", "dí dỏm, đời thường, hài kịch", "Giọng nam phong cách lồng tiếng Ngô Mẫn Đạt dí dỏm, hợp vai phụ hài hước và đối thoại phim Hồng Kông."),
    "tieng-viet--thai-giam-cong-cong": ("male", "character_acting", "cao vút, cách điệu, cổ trang", "Giọng nam nhân vật cổ trang cách điệu, phù hợp lồng tiếng tiểu phẩm hài, phim cổ trang và hoạt hình."),
    "tieng-viet--giong-nu-hong-kong": ("female", "character_acting", "sắc sảo, kịch tính, phim TVB", "Giọng nữ phong cách lồng tiếng phim TVB Hồng Kông sắc sảo, giàu cảm xúc cho đối thoại phim và drama."),
    "tieng-viet--gia-cat-luong": ("male", "character_acting", "trầm uy, điềm tĩnh, cổ trang", "Giọng nam trầm uy điềm tĩnh phong cách mưu sĩ cổ trang, hợp phim lịch sử, Tam Quốc và kể chuyện kiếm hiệp."),
    "tieng-viet--han-tin": ("male", "news_history", "hào sảng, uy lực, sử thi", "Giọng nam hào sảng uy lực đậm chất tướng lĩnh sa trường, hợp video lịch sử, quân sự và sử thi cổ đại."),
    "tieng-viet--tao-thao": ("male", "character_acting", "trầm lạnh, quyền uy, đa nghi", "Giọng nam trầm quyền uy giàu chiều sâu nội tâm, hợp nhân vật bá chủ cổ trang, lịch sử và phân tích mưu lược."),
    "tieng-viet--zmai-tao-thao": ("male", "character_acting", "trầm uy, sắc lạnh, cổ trang", "Giọng nam Tào Tháo trầm uy sắc lạnh, phù hợp lồng tiếng nhân vật lịch sử, kiếm hiệp và mưu lược cổ đại."),
    "tieng-viet--van-phi-duong": ("male", "character_acting", "hào hiệp, mạnh mẽ, kiếm hiệp", "Giọng nam kiếm hiệp mạnh mẽ dứt khoát, phù hợp đọc truyện tiên hiệp, kiếm hiệp và lồng tiếng nhân vật."),
    "tieng-viet--duy-onyx": ("male", "mindset_story", "trầm sâu, ấm áp, tự sự", "Giọng nam trầm sâu giàu chất điện ảnh, rất hợp kể chuyện đời thường, tản văn đêm khuya và phóng sự văn hoá."),
    "tieng-viet--duong-tin-tuc": ("male", "news_history", "nghiêm túc, sắc gọn, pháp luật", "Giọng nam bản tin nghiêm túc sắc gọn, chuyên đọc tin pháp luật, hồ sơ vụ án và thời sự điều tra."),
    "tieng-viet--giong-ke-truyen-ma": ("male", "news_history", "trầm khàn, u ám, rùng rợn", "Giọng nam trầm chậm giàu không khí liêu trai, chuyên kể truyện ma đêm khuya, kinh dị và hồ sơ bí ẩn."),
    "tieng-viet--ngoc-ngan": ("male", "news_history", "trầm ấm, từng trải, kể chuyện", "Giọng nam trung niên từng trải, nhả chữ chậm rãi cuốn hút cho kể chuyện đêm khuya, truyện ma và hồi ký."),
    "tieng-viet--zmai-ngoc-ngan": ("male", "news_history", "trầm chậm, ma mị, kể chuyện", "Giọng nam kể chuyện đêm khuya trầm ấm, đặc biệt phù hợp truyện ma, bí ẩn tâm linh và chuyện đời xưa."),
    "tieng-viet--giong-triet-ly": ("male", "mindset_story", "trầm tĩnh, sâu sắc, chiêm nghiệm", "Giọng nam trầm tĩnh giàu suy tư, phù hợp đọc sách triết lý, bài học cuộc sống, tâm lý và chữa lành."),
    "tieng-viet--zmai-quoc-bao-triet-ly": ("male", "mindset_story", "trầm ấm, chiêm nghiệm, sâu lắng", "Giọng nam Quốc Bảo trầm ấm sâu lắng, chuyên đọc tản văn triết lý, phát triển bản thân và sách nói."),
    "tieng-viet--phap-van": ("male", "mindset_story", "từ tốn, an nhiên, tĩnh tại", "Giọng nam trầm từ tốn mang năng lượng an nhiên, rất hợp đọc Phật pháp, thiền định, đạo lý và chữa lành."),
    "tieng-viet--thien-tam": ("male", "mindset_story", "trầm ấm, thanh tịnh, nhẹ nhàng", "Giọng nam trầm ấm thanh tịnh, nhịp đọc êm dịu phù hợp nội dung tâm linh, Phật pháp, thiền và giấc ngủ."),
    "tieng-viet--zmai-phat-phap-viet-nam": ("male", "mindset_story", "trang nghiêm, từ bi, tĩnh lặng", "Giọng nam trầm trang nghiêm và tĩnh tại, chuyên đọc kinh sách Phật pháp, bài giảng đạo lý và thiền chữa lành."),
    "tieng-viet--giong-trung-nien": ("male", "news_history", "chững chạc, điềm đạm, lịch sử", "Giọng nam trung niên điềm đạm đáng tin cậy, hợp kể chuyện lịch sử, di sản văn hoá và phim tài liệu."),
    "tieng-viet--google-nu": ("female", "character_acting", "rõ đều, quen thuộc, review truyện", "Giọng nữ tổng hợp rõ chữ đặc trưng, thường dùng cho review truyện tiên hiệp, tóm tắt phim và clip viral."),
    "tieng-viet--hkt": ("male", "tech_finance_edu", "rõ ràng, mạch lạc, kỹ thuật", "Giọng nam trẻ mạch lạc, phát âm thuật ngữ gọn gàng phù hợp hướng dẫn lập trình, công nghệ, AI và phần mềm."),
    "tieng-viet--huyen-trang": ("female", "viral_entertainment", "trẻ trung, tự nhiên, giải trí", "Giọng nữ trẻ trung cuốn hút, phù hợp bình luận showbiz, review phim ảnh, lifestyle và mạng xã hội."),
    "tieng-viet--lac-phi": ("female", "character_acting", "kịch tính, giàu nhịp, tiểu thuyết", "Giọng nữ giàu kịch tính và tiết tấu, hợp đọc truyện trinh thám, ngôn tình hiện đại và đối thoại nhân vật."),
    "tieng-viet--le-hang": ("female", "mindset_story", "mềm mại, cảm xúc, đọc truyện", "Giọng nữ mềm mại giàu cảm xúc, phù hợp đọc tiểu thuyết, truyện dài kỳ và kể chuyện tâm lý."),
    "tieng-viet--mai-phuong-1": ("female", "tech_finance_edu", "chuẩn mực, sáng rõ, thuyết minh", "Giọng nữ chuẩn mực sáng rõ, phù hợp thuyết minh kinh tế, đô thị, địa lý, tài chính và phim giới thiệu."),
    "tieng-viet--mai-phuong-2": ("female", "tech_finance_edu", "thanh lịch, mạch lạc, kiến thức", "Giọng nữ thanh lịch mạch lạc, truyền tải thông tin rõ ràng cho video kiến thức, kinh doanh và giáo dục."),
    "tieng-viet--mc-lai-van-sam": ("male", "viral_entertainment", "gần gũi, hóm hỉnh, dẫn chương trình", "Giọng nam MC truyền hình thân thuộc, dí dỏm và lôi cuốn cho gameshow, đố vui kiến thức và dẫn chương trình."),
    "tieng-viet--minh-quan-1": ("male", "tech_finance_edu", "sáng rõ, chuẩn xác, khoa học", "Giọng nam sáng rõ chuẩn xác, rất hợp thuyết minh khoa học, công nghệ 3D, kỹ thuật và giáo dục."),
    "tieng-viet--minh-quan-2": ("male", "news_history", "trầm vang, lôi cuốn, trinh thám", "Giọng nam trầm vang giàu sức gợi, phù hợp đọc truyện lịch sử, trinh thám kỳ bí và hồ sơ xưa."),
    "tieng-viet--manh-dung": ("male", "viral_entertainment", "năng động, thuyết phục, quảng cáo", "Giọng nam năng động giàu sức thuyết phục, phù hợp TVC quảng cáo, giới thiệu sản phẩm và ra mắt dịch vụ."),
    "tieng-viet--zmai-manh-dung": ("male", "tech_finance_edu", "rõ nét, chuyên nghiệp, thuyết minh", "Giọng nam Mạnh Dũng rõ nét chuyên nghiệp, phù hợp thuyết minh sản phẩm, doanh nghiệp và kiến thức."),
    "tieng-viet--zmai-manh-dung-2-0-beta": ("male", "tech_finance_edu", "mượt mà, hiện đại, đa dụng", "Giọng nam Mạnh Dũng 2.0 mượt mà rõ chữ, hợp thuyết minh công nghệ, tài chính và giới thiệu sản phẩm."),
    "tieng-viet--nam-minh": ("male", "mindset_story", "êm ái, truyền cảm, kể chuyện", "Giọng nam êm ái giàu hình ảnh, phù hợp đọc truyện văn học, cổ tích, du ký và kể chuyện đêm khuya."),
    "tieng-viet--nguyet-nga": ("female", "mindset_story", "ấm áp, mộc mạc, nhân văn", "Giọng nữ ấm áp mộc mạc, giàu sự đồng cảm cho truyện ngắn gia đình, đời thường và tản văn chữa lành."),
    "tieng-viet--ngan-nguyen": ("female", "mindset_story", "sâu lắng, thủ thỉ, tâm sự", "Giọng nữ thủ thỉ sâu lắng rất hợp podcast tâm sự đêm khuya, tâm lý học, chữa lành và đọc sách."),
    "tieng-viet--ngoc-huyen-1": ("female", "character_acting", "linh hoạt, sắc nét, tiên hiệp", "Giọng nữ đọc truyện linh hoạt, nhấn nhá rõ cho audiobook tiên hiệp, huyền huyễn và tiểu thuyết dài tập."),
    "tieng-viet--ngoc-huyen-2": ("female", "mindset_story", "nhẹ nhàng, trong trẻo, tự sự", "Giọng nữ nhẹ nhàng trong trẻo, hợp kể chuyện thôn quê, đời thường và sách nói thư giãn."),
    "tieng-viet--ngoc-huyen-3": ("female", "character_acting", "sinh động, rõ nhịp, truyện dài", "Giọng nữ sinh động giữ nhịp tốt cho truyện mạng, tiểu thuyết nhiều nhân vật và review truyện."),
    "tieng-viet--ngoc-huyen-4": ("female", "mindset_story", "thanh thoát, êm dịu, tản văn", "Giọng nữ thanh thoát êm dịu như mưa đầu mùa, rất hợp tản văn, thơ, thiền và video thư giãn."),
    "tieng-viet--zmai-ngoc-huyen": ("female", "tech_finance_edu", "chuẩn rõ, tin cậy, hướng dẫn", "Giọng nữ Ngọc Huyền phát âm chuẩn rõ, phù hợp bản tin hướng dẫn, an toàn giao thông và thuyết minh."),
    "tieng-viet--zmai-ngoc-huyen-2-0": ("female", "mindset_story", "mượt mà, tự nhiên, kể chuyện", "Giọng nữ Ngọc Huyền 2.0 tự nhiên mượt mà, hợp sách nói, kể chuyện và thuyết minh nhẹ nhàng."),
    "tieng-viet--zmai-ngoc-huyen-24k": ("female", "mindset_story", "trong sáng, chi tiết, audiobook", "Giọng nữ Ngọc Huyền bản thu trong sáng chi tiết, phù hợp đọc sách, podcast và dẫn chuyện tinh tế."),
    "tieng-viet--zmai-ngoc-huyen-vbbe-2": ("female", "tech_finance_edu", "rõ chữ, cân bằng, thuyết minh", "Giọng nữ Ngọc Huyền cân bằng rõ chữ, dễ nghe cho video giải thích kiến thức, giáo dục và tin tức."),
    "tieng-viet--phong-vien-nam": ("male", "news_history", "chuyên nghiệp, rõ ràng, thời sự", "Giọng nam phóng viên hiện trường chuyên nghiệp, nhịp đọc dứt khoát cho bản tin thời sự và phóng sự điều tra."),
    "tieng-viet--review-truyen": ("female", "viral_entertainment", "nhanh gọn, cuốn hút, review", "Giọng nữ hoạt ngôn bắt nhịp nhanh, chuyên review truyện tiên hiệp, tóm tắt phim và nội dung viral."),
    "tieng-viet--son-tran": ("male", "news_history", "trầm chuẩn, chính luận, kinh tế", "Giọng nam bản tin chính luận trầm chuẩn, phù hợp tin tức thời sự, hội nghị kinh tế và báo cáo doanh nghiệp."),
    "tieng-viet--theanh28-trending": ("female", "viral_entertainment", "trẻ trung, bắt trend, giải trí", "Giọng nữ bản tin giải trí nhanh, năng động kiểu Theanh28 cho tin nóng mạng xã hội, hài và TikTok viral."),
    "tieng-viet--thao-chi": ("female", "news_history", "điềm tĩnh, sắc nét, trinh thám", "Giọng nữ điềm tĩnh sắc nét, hợp đọc truyện điều tra, hồ sơ trinh thám và thuyết minh bí ẩn."),
    "tieng-viet--thao-trinh": ("female", "mindset_story", "dịu êm, giàu cảm xúc, tiểu thuyết", "Giọng nữ dịu êm truyền cảm, phù hợp đọc tiểu thuyết tâm lý, ngôn tình và kể chuyện cảm xúc."),
    "tieng-viet--tung-dang": ("male", "mindset_story", "trầm ấm, từng trải, chiêm nghiệm", "Giọng nam trầm ấm đầy chiêm nghiệm, rất hợp podcast trưởng thành, sách kỹ năng sống và tản văn tâm lý."),
    "tieng-viet--tuong-vy": ("female", "mindset_story", "trong trẻo, ngọt ngào, cổ tích", "Giọng nữ trong trẻo ngọt ngào, phù hợp kể chuyện cổ tích, sách thiếu nhi nhẹ nhàng và hoạt hình ấm áp."),
    "tieng-viet--dinh-quan": ("male", "tech_finance_edu", "điềm đạm, hiện đại, công nghệ", "Giọng nam điềm đạm hiện đại, rất hợp bình luận xu hướng công nghệ, AI, truyền thông số và xã hội."),
    "tieng-viet--zmai-nu-long-tieng-phim-viet-nam": ("female", "character_acting", "biểu cảm, tự nhiên, điện ảnh", "Giọng nữ lồng tiếng phim chuyên nghiệp, giàu biểu cảm cho đối thoại nhân vật và phim truyền hình."),
    "tieng-viet--zmai-thu-ha-viet-nam": ("female", "mindset_story", "thanh nhẹ, dịu dàng, truyền cảm", "Giọng nữ Thu Hà thanh nhẹ dịu dàng, phù hợp đọc sách, tản văn, văn hoá và dẫn chuyện nhẹ nhàng."),
    "tieng-viet--zmai-thanh-tung-viet-nam": ("male", "news_history", "trầm vững, đĩnh đạc, phóng sự", "Giọng nam Thanh Tùng trầm vững đĩnh đạc, phù hợp phóng sự tài liệu, lịch sử và bản tin chuyên đề."),
    "tieng-viet--zmai-nam-ke-chuyen-viet-nam": ("male", "mindset_story", "ấm áp, gần gũi, kể chuyện", "Giọng nam kể chuyện ấm áp gần gũi, hợp audiobook, truyện ngắn đời thường và tâm sự đêm khuya."),
    "tieng-viet--zmai-nu-rv-vip": ("female", "viral_entertainment", "sắc nét, cuốn hút, review VIP", "Giọng nữ chuyên review phim & sản phẩm nhịp nhanh cuốn hút, tối ưu giữ chân người xem trên Shorts/Reels."),
    "tieng-anh--zmai-jett-gritty-and-spunky": ("male", "character_acting", "gritty, spunky, expressive", "Gritty and spunky English male voice with bold attitude, suited for action characters, gaming, and edgy promos."),
}

VERIFIED_GENDERS: dict[str, str] = {
    "tieng-anh--arctic": "male",
    "tieng-anh--brian": "male",
    "tieng-anh--brian-wife": "female",
    "tieng-anh--bryce": "male",
    "tieng-anh--cori": "female",
    "tieng-anh--daden1": "male",
    "tieng-anh--ibrahim": "male",
    "tieng-anh--jessica-me": "female",
    "tieng-anh--joe": "male",
    "tieng-anh--john": "male",
    "tieng-anh--kristin": "female",
    "tieng-anh--kusal": "male",
    "tieng-anh--lessac": "female",
    "tieng-anh--libritts": "female",
    "tieng-anh--linda-johnson": "female",
    "tieng-anh--norman": "male",
    "tieng-anh--ryan": "male",
    "tieng-anh--sam": "male",
    "tieng-bo-dao-nha--saydi-pt-guilherme-serious-and-diplomatic": "male",
    "tieng-trung--saydi-zh-yi-min-young-slow-and-steady": "male",
    "elevenlabs--vi--fbEKjKzrR5ydRXc3GwQs": "male",
    "elevenlabs--en--B0Vi3hh4738a29Fq3Owq": "male",
    "elevenlabs--en--TKBQS2y8TzX8boRuPYmq": "male",
    "elevenlabs--fr--i8BE4DmhflI3eEyk7Bs4": "male",
    "elevenlabs--fr--cb14R0Vri21fS7sAIYVo": "male",
    "elevenlabs--es--qUyvAhSvf6N0wHfEvceP": "male",
    "elevenlabs--pt--4Vd8BSpWXRFfWbktrpKO": "male",
    "elevenlabs--pt--CeUsUI3v8fHdYX8kHpXa": "male",
    "elevenlabs--pt--raLMN6BP7CBy5wGaLVuK": "male",
    "elevenlabs--ko--gJSDQIpSQ56NBGhorBfg": "male",
    "elevenlabs--ko--i8BE4DmhflI3eEyk7Bs4": "male",
    "elevenlabs--ko--CeUsUI3v8fHdYX8kHpXa": "male",
    "elevenlabs--zh--ZQ45Xiky4ENZqOdRnyjs": "male",
}

_USE_CASE_PRIORS = {
    "characters_animation": ("character_acting", 7),
    "character-voice": ("character_acting", 7),
    "informative_educational": ("tech_finance_edu", 7),
    "educational": ("tech_finance_edu", 7),
    "social_media": ("viral_entertainment", 7),
    "social-media": ("viral_entertainment", 7),
    "advertisement": ("viral_entertainment", 7),
    "entertainment_tv": ("viral_entertainment", 6),
    "entertainment": ("viral_entertainment", 6),
    "gaming": ("character_acting", 6),
    "narrative_story": ("mindset_story", 5),
    "storytelling": ("mindset_story", 5),
    "narration": ("tech_finance_edu", 3),
    "conversational": ("conversational", 5),
}

_DOMAIN_RULES: dict[str, list[tuple[str, int]]] = {
    "news_history": [
        ("documentary", 6), ("documentaries", 6), ("news", 6), ("journalis", 6),
        ("investigative", 7), ("true crime", 7), ("crime", 5), ("mystery", 5),
        ("thriller", 5), ("suspense", 5), ("histor", 6), ("military", 6),
        ("broadcast", 5), ("anchor", 6), ("serious", 3), ("authoritative", 4),
        ("commanding", 4), ("gravitas", 5), ("diplomatic", 4), ("political", 5),
        ("thời sự", 7), ("tin tức", 6), ("bản tin", 6), ("điều tra", 7),
        ("lịch sử", 6), ("quân sự", 7), ("bí ẩn", 5), ("phóng sự", 6),
    ],
    "mindset_story": [
        ("audiobook", 6), ("meditation", 7), ("mindfulness", 7), ("sleep", 6),
        ("bedtime", 6), ("healing", 7), ("soothing", 6), ("calming", 5),
        ("gentle", 4), ("intimate", 5), ("reflective", 6), ("philosoph", 6),
        ("poetry", 6), ("poetic", 6), ("spiritual", 6), ("relax", 5),
        ("memoir", 6), ("literature", 6), ("emotional", 3), ("soulful", 5),
        ("melanchol", 5), ("whisper", 5), ("soft and warm", 5), ("storytell", 4),
        ("tâm lý", 7), ("chữa lành", 7), ("triết lý", 7), ("sách nói", 6),
        ("tản văn", 6), ("sâu lắng", 6), ("điềm tĩnh", 4), ("nhẹ nhàng", 4),
        ("trầm ấm", 4), ("cổ tích", 5), ("kể chuyện", 4),
    ],
    "tech_finance_edu": [
        ("e-learning", 7), ("elearning", 7), ("educational", 6), ("education", 6),
        ("tutorial", 6), ("explainer", 7), ("corporate", 6), ("business", 5),
        ("finance", 7), ("financial", 7), ("science", 6), ("scientific", 6),
        ("medical", 6), ("technical", 6), ("technology", 6), ("training", 5),
        ("presentation", 5), ("academic", 6), ("lecture", 6), ("instructor", 6),
        ("professor", 6), ("articulate", 4), ("informative", 6), ("precise", 4),
        ("thuyết minh", 6), ("kiến thức", 6), ("khoa học", 7), ("công nghệ", 7),
        ("tài chính", 7), ("kinh tế", 6), ("giáo dục", 6), ("bài giảng", 6),
    ],
    "viral_entertainment": [
        ("commercial", 6), ("advertisement", 6), ("promo", 6), ("ads ", 5),
        ("for ads", 6), ("ads,", 6), ("ads &", 6), ("tiktok", 7), ("reels", 7),
        ("shorts", 6), ("youtube", 5), ("social media", 6), ("upbeat", 5),
        ("energetic", 5), ("high-energy", 6), ("high energy", 6), ("exciting", 5),
        ("enthusiastic", 5), ("hype", 6), ("sport", 6), ("radio dj", 6),
        ("emcee", 6), ("tv host", 6), ("event host", 5), ("vlog", 5), ("viral", 7),
        ("review", 6), ("quảng cáo", 6), ("bình luận", 5), ("hoạt ngôn", 6),
        ("sôi nổi", 5), ("năng động", 5),
    ],
    "character_acting": [
        ("character", 6), ("animation", 6), ("anime", 7), ("cartoon", 6),
        ("video game", 6), ("gaming", 5), ("rpg", 6), ("fantasy", 6),
        ("villain", 7), ("hero", 5), ("roleplay", 7), ("acting", 6),
        ("theatrical", 6), ("dramatic", 4), ("dubbing", 5), ("fiction", 4),
        ("detective", 4), ("heist", 5),
        ("lồng tiếng", 6), ("nhân vật", 6), ("hoạt hình", 6), ("cổ trang", 6),
        ("kiếm hiệp", 6),
    ],
    "conversational": [
        ("conversational", 6), ("casual", 5), ("podcast", 5), ("chat", 5),
        ("everyday", 5), ("dialogue", 4), ("unscripted", 5), ("friendly", 3),
        ("natural-sounding synthetic voice", 5), ("स्वाभाविक", 5),
        ("自然流畅", 5), ("自然で聞き取りやすい", 5), ("sonido natural", 5),
        ("som natural", 5), ("son naturel", 5), ("suono naturale", 5),
        ("the small town woke up slowly", 4),
        ("đối thoại", 5), ("trò chuyện", 5), ("đời thường", 4),
    ],
}

_VI_TONE_TRAITS = (
    "trầm ấm", "trầm", "điềm tĩnh", "điềm đạm", "nhẹ nhàng", "dịu dàng",
    "sâu lắng", "ngọt ngào", "trong trẻo", "ấm áp", "truyền cảm", "giàu ngữ điệu",
    "cảm xúc", "đĩnh đạc", "chuẩn mực", "rõ ràng", "mạch lạc", "dứt khoát",
    "nhanh", "sôi nổi", "năng động", "hoạt ngôn", "trẻ trung", "tự nhiên",
    "chuyên nghiệp", "hài hước", "kịch tính", "biểu cảm",
)

_EN_TONE_TRAITS = (
    ("deep", "deep"),
    ("warm", "warm"),
    ("calm", "calm"),
    ("soothing", "soothing"),
    ("gentle", "gentle"),
    ("soft", "soft"),
    ("smooth", "smooth"),
    ("clear", "clear"),
    ("crisp", "crisp"),
    ("articulate", "articulate"),
    ("authoritative", "authoritative"),
    ("confident", "confident"),
    ("serious", "serious"),
    ("steady", "steady"),
    ("measured", "measured"),
    ("natural", "natural"),
    ("friendly", "friendly"),
    ("conversational", "conversational"),
    ("energetic", "energetic"),
    ("upbeat", "upbeat"),
    ("lively", "lively"),
    ("bright", "bright"),
    ("playful", "playful"),
    ("cheerful", "cheerful"),
    ("expressive", "expressive"),
    ("dramatic", "dramatic"),
    ("emotional", "emotional"),
    ("raspy", "raspy"),
    ("gritty", "gritty"),
    ("rich", "rich"),
    ("resonant", "resonant"),
    ("youthful", "youthful"),
    ("mature", "mature"),
)


def normalize_voice_name(value: str) -> str:
    """Keep one name in the source language, without changing the ID or transcript."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Tên giọng phải là chuỗi có nội dung")
    return unicodedata.normalize("NFC", " ".join(value.split()))


def _infer_gender(record: dict) -> str:
    g = (record.get("gender") or "").strip().lower()
    if g in ("male", "female"):
        return g
    vid = record["id"]
    if vid in CURATED_VOICES:
        return CURATED_VOICES[vid][0]
    if vid in VERIFIED_GENDERS:
        return VERIFIED_GENDERS[vid]
    low = vid.lower()
    if any(f"--{p}" in low for p in ("af-", "bf-", "jf-", "zf-", "ef-", "ff-", "if-", "pf-", "hf-")):
        return "female"
    if any(f"--{p}" in low for p in ("am-", "bm-", "jm-", "zm-", "em-", "im-", "pm-", "hm-")):
        return "male"
    desc = f"{record.get('name') or ''} {record.get('description') or ''}".lower()
    if re.search(r"\b(female|woman|girl|she|her)\b|giọng nữ|\bnữ\b", desc):
        return "female"
    if re.search(r"\b(male|man|boy|he|his)\b|giọng nam|\bnam\b", desc):
        return "male"
    return "male"


def _infer_use_case(record: dict) -> str:
    raw_uc = (record.get("useCase") or "").strip().lower()
    if raw_uc in CANONICAL_USE_CASES and raw_uc != "conversational":
        return raw_uc
    vid = record["id"]
    if vid in CURATED_VOICES:
        return CURATED_VOICES[vid][1]

    persona = f"{vid} {record.get('name') or ''} {record.get('description') or ''}".lower()
    full = f"{persona} {record.get('script') or ''}".lower()

    if any(k in persona for k in (
        "--am-santa", "--pm-santa", "--em-santa", "santa claus", "father christmas",
        "child voice", "kid voice", "little girl", "little boy", "baby voice",
        "chipmunk", "cartoon monster", "goblin", "witch voice", "giọng bé", "thiếu nhi",
    )):
        return "child_novelty"

    scores = {k: 0 for k in CANONICAL_USE_CASES}
    if raw_uc in _USE_CASE_PRIORS:
        cat, pts = _USE_CASE_PRIORS[raw_uc]
        scores[cat] += pts

    for cat, pairs in _DOMAIN_RULES.items():
        for kw, pts in pairs:
            if kw in persona:
                scores[cat] += pts
            elif kw in full:
                scores[cat] += max(1, pts // 2)

    best_cat, best_score = max(scores.items(), key=lambda kv: kv[1])
    if best_score > 0:
        return best_cat
    if any(w in persona for w in ("deep", "low-pitched", "serious", "stern", "mature")):
        return "news_history"
    if any(w in persona for w in ("warm", "calm", "soft", "sweet", "smooth", "mellow")):
        return "mindset_story"
    if any(w in persona for w in ("bright", "cheerful", "lively", "playful", "youthful")):
        return "viral_entertainment"
    if any(w in persona for w in ("clear", "crisp", "neutral", "steady", "professional")):
        return "tech_finance_edu"
    return "conversational"


def _infer_tone(record: dict, use_case: str) -> str:
    existing = (record.get("tone") or "").strip()
    if existing:
        return unicodedata.normalize("NFC", " ".join(existing.split()))
    vid = record["id"]
    if vid in CURATED_VOICES:
        return CURATED_VOICES[vid][2]

    hay = f"{record.get('name') or ''} {record.get('description') or ''}".lower()
    vi_hits: list[str] = []
    for trait in _VI_TONE_TRAITS:
        if trait in hay and not any(trait in prev for prev in vi_hits):
            vi_hits.append(trait)
            if len(vi_hits) == 3:
                break
    if vi_hits:
        return ", ".join(vi_hits)

    en_hits: list[str] = []
    for needle, label in _EN_TONE_TRAITS:
        if re.search(rf"\b{re.escape(needle)}\b", hay) and label not in en_hits:
            en_hits.append(label)
            if len(en_hits) == 3:
                break
    if en_hits:
        return ", ".join(en_hits)

    vi_default, en_default = DEFAULT_TONE_BY_USE_CASE[use_case]
    return vi_default if record["language"] == "vi" else en_default


def _infer_description(record: dict, gender: str, use_case: str, tone: str) -> str:
    existing = (record.get("description") or "").strip()
    if existing:
        return unicodedata.normalize("NFC", existing)
    vid = record["id"]
    if vid in CURATED_VOICES:
        return CURATED_VOICES[vid][3]
    if record["language"] == "vi":
        g_vi = "nữ" if gender == "female" else "nam"
        return f"Giọng {g_vi} {tone}, phù hợp {USE_CASE_DESC_VI[use_case]}."
    g_en = "Female" if gender == "female" else "Male"
    return f"{g_en} voice ({tone}), suited for {USE_CASE_DESC_EN[use_case]}."


def normalize_voice_metadata(record: dict) -> dict:
    """Chuẩn hoá đầy đủ gender, useCase (5+2 nhóm chủ đề), tone và description."""
    out = dict(record)
    out["name"] = normalize_voice_name(out["name"])
    gender = _infer_gender(out)
    prev_uc = (out.get("useCase") or "").strip().lower()
    use_case = _infer_use_case(out)
    if prev_uc and prev_uc != use_case and out.get("tone") in DEFAULT_TONE_BY_USE_CASE.get(prev_uc, ()):
        out["tone"] = None
    tone = _infer_tone(out, use_case)
    description = _infer_description(out, gender, use_case, tone)
    out["gender"] = gender
    out["useCase"] = use_case
    out["tone"] = tone
    out["description"] = description
    return out


def read_catalog(path: Path) -> list[dict]:
    """Luôn đọc bản đầy đủ khi cập nhật, không dùng các hàng rút gọn."""
    index = json.loads(path.read_text(encoding="utf-8"))
    if "languageNames" not in index:
        return index["voices"]
    rows = {}
    for code in index["languageNames"]:
        part = path.parent / "voices" / f"{code}.json"
        for row in json.loads(part.read_text(encoding="utf-8"))["voices"]:
            rows[row["id"]] = row
    return [rows[item["id"]] for item in index["voices"]]


def _save(path: Path, data) -> None:
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(path)


def write_catalog(path: Path, voices: list[dict]) -> None:
    rows = []
    seen = set()
    for voice in voices:
        if not all(voice.get(key) for key in ("id", "name", "language", "audio", "source")):
            raise ValueError(f"Thiếu dữ liệu giọng: {voice.get('id')}")
        if voice["language"] not in LANG_MAP:
            raise ValueError(f"Mã ngôn ngữ chưa có trong languages.json: {voice['language']}")
        if voice["id"] in seen:
            raise ValueError(f"ID giọng trùng: {voice['id']}")
        seen.add(voice["id"])
        normalized = normalize_voice_metadata(voice)
        record = {key: normalized.get(key) for key in FIELDS}
        for key in ("providerId", "sha256", "scriptSource"):
            if voice.get(key):
                record[key] = voice[key]
        rows.append(record)
    if not rows:
        raise ValueError("Danh sách giọng trống")
    folder = path.parent / "voices"
    folder.mkdir(parents=True, exist_ok=True)
    groups = {code: [] for code in LANG_MAP}
    summaries = []
    for row in rows:
        groups[row["language"]].append(row)
        summary = {k: row[k] for k in SUMMARY_FIELDS}
        for key in ("providerId", "sha256"):
            if key in row:
                summary[key] = row[key]
        if not row["script"]:
            summary["hasScript"] = False
        summaries.append(summary)
    labels = []
    for code, group in groups.items():
        _save(folder / f"{code}.json", {"voices": group})
        labels.append({"code": code, "name": LANG_MAP[code], "count": len(group)})
    _save(path.with_name("languages.json"), labels)
    _save(path, {"languageNames": LANG_MAP, "voices": summaries})


if __name__ == "__main__":
    all_rows = read_catalog(CATALOG_PATH)
    write_catalog(CATALOG_PATH, all_rows)
    print(f"Normalized {len(all_rows)} voices in {CATALOG_PATH}")
