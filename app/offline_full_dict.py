"""
Ultra-fast Offline Full English-Vietnamese Dictionary Engine (108,854 words).
Features:
- O(1) indexed lookups via SQLite B-Tree (~0.02ms per word).
- SQLite Memory-Mapped I/O (PRAGMA mmap_size = 256MB) for instant RAM-speed reads.
- Thread-safe read-only connection pooling.
- Advanced Lemmatization Engine:
  * Irregular verbs (went -> go, saw -> see, bought -> buy, taken -> take).
  * Irregular plurals (children -> child, mice -> mouse, teeth -> tooth).
  * Adverb inflections (-ly -> base, -ily -> -y, -ally -> -ic).
  * Comparatives / Superlatives (-er, -est, -ier, -iest, better -> good, best -> good).
  * Nominalizations (-ness -> base/-y, -ment -> base, -ation/-ition/-tion/-sion -> base).
  * Hyphenated compound words (cutting-edge, well-known, state-of-the-art, user-friendly).
  * Standard inflections (s, es, ies, ves, ed, ing with double-consonant reduction).
  * Automatic cross-reference resolution (* xem go, (như) cheque).
- High-performance Bulk Lookups using indexed queries (WHERE word COLLATE NOCASE IN (...)).
- Robust Vietnamese meaning sanitizer (`clean_vietnamese_meaning`) that never returns empty or garbage characters.
"""

import os
import re
import sqlite3
import threading
import logging
from functools import lru_cache
from typing import Optional, Dict, Any, List, Tuple, Set

logger = logging.getLogger(__name__)

# Đường dẫn tới cơ sở dữ liệu từ điển 108K từ
DICT_DB_PATH = os.path.join(os.path.dirname(__file__), "dict_av.db")

# Thread-local storage để đảm bảo thread-safety tuyệt đối
_local = threading.local()

POS_MAP = {
    'danh từ': 'noun',
    'động từ': 'verb',
    'ngoại động từ': 'verb',
    'nội động từ': 'verb',
    'tính từ': 'adjective',
    'phó từ': 'adverb',
    'trạng từ': 'adverb',
    'giới từ': 'preposition',
    'liên từ': 'conjunction',
    'thán từ': 'interjection',
    'đại từ': 'pronoun',
}

VN_CHAR_REGEX = re.compile(
    r'[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]',
    re.IGNORECASE
)

# ---------------------------------------------------------------------------
# High-Priority Common Word Overrides (Checked before SQLite lookup)
# ---------------------------------------------------------------------------
COMMON_WORD_OVERRIDES: Dict[str, Dict[str, Any]] = {
    'a': {
        'word': 'a',
        'ipa': '/ə/',
        'pos': 'article',
        'meaning_vi': 'một (mạo từ bất định)',
        'example_sentence': 'She bought a book yesterday.',
        'example_vi': 'Cô ấy đã mua một cuốn sách hôm qua.'
    },
    'an': {
        'word': 'an',
        'ipa': '/æn/',
        'pos': 'article',
        'meaning_vi': 'một (mạo từ bất định trước nguyên âm)',
        'example_sentence': 'He ate an apple for breakfast.',
        'example_vi': 'Anh ấy đã ăn một quả táo cho bữa sáng.'
    },
    'the': {
        'word': 'the',
        'ipa': '/ðə/',
        'pos': 'article',
        'meaning_vi': 'cái, con, người, ấy (mạo từ xác định)',
        'example_sentence': 'The sun rises in the east.',
        'example_vi': 'Mặt trời mọc ở hướng đông.'
    },
    'i': {
        'word': 'I',
        'ipa': '/aɪ/',
        'pos': 'pronoun',
        'meaning_vi': 'tôi (đại từ nhân xưng chủ ngữ)',
        'example_sentence': 'I am learning English every day.',
        'example_vi': 'Tôi đang học tiếng Anh mỗi ngày.'
    },
    "don't": {
        'word': "don't",
        'ipa': '/doʊnt/',
        'pos': 'verb',
        'meaning_vi': 'không (dạng rút gọn của do not)',
        'example_sentence': "I don't know the answer.",
        'example_vi': 'Tôi không biết câu trả lời.'
    },
    "doesn't": {
        'word': "doesn't",
        'ipa': '/ˈdʌz.ənt/',
        'pos': 'verb',
        'meaning_vi': 'không (dạng rút gọn của does not)',
        'example_sentence': "He doesn't like spicy food.",
        'example_vi': 'Anh ấy không thích đồ ăn cay.'
    },
    "didn't": {
        'word': "didn't",
        'ipa': '/ˈdɪd.ənt/',
        'pos': 'verb',
        'meaning_vi': 'đã không (dạng rút gọn của did not)',
        'example_sentence': "They didn't arrive on time.",
        'example_vi': 'Họ đã không đến đúng giờ.'
    },
    "won't": {
        'word': "won't",
        'ipa': '/woʊnt/',
        'pos': 'verb',
        'meaning_vi': 'sẽ không (dạng rút gọn của will not)',
        'example_sentence': "I won't let you down.",
        'example_vi': 'Tôi sẽ không làm bạn thất vọng.'
    },
    "can't": {
        'word': "can't",
        'ipa': '/kænt/',
        'pos': 'verb',
        'meaning_vi': 'không thể (dạng rút gọn của cannot)',
        'example_sentence': "She can't swim yet.",
        'example_vi': 'Cô ấy vẫn chưa biết bơi.'
    },
    'quick': {
        'word': 'quick',
        'ipa': '/kwɪk/',
        'pos': 'adjective',
        'meaning_vi': 'nhanh, mau lẹ, nhạy bén',
        'example_sentence': 'He gave a quick answer to the question.',
        'example_vi': 'Anh ấy đã trả lời nhanh câu hỏi.'
    },
    'cherry': {
        'word': 'cherry',
        'ipa': '/ˈtʃer.i/',
        'pos': 'noun',
        'meaning_vi': 'quả anh đào, cây anh đào',
        'example_sentence': 'She picked a ripe cherry from the tree.',
        'example_vi': 'Cô ấy đã hái một quả anh đào chín từ trên cây.'
    },
    'sustainable': {
        'word': 'sustainable',
        'ipa': '/səˈsteɪ.nə.bəl/',
        'pos': 'adjective',
        'meaning_vi': 'bền vững, thân thiện với môi trường',
        'example_sentence': 'We need sustainable solutions for climate change.',
        'example_vi': 'Chúng ta cần các giải pháp bền vững cho biến đổi khí hậu.'
    },
    'vegetables': {
        'word': 'vegetables',
        'ipa': '/ˈvedʒ.tə.bəlz/',
        'pos': 'noun',
        'meaning_vi': 'rau củ quả, rau xanh',
        'example_sentence': 'Eating fresh vegetables is good for your health.',
        'example_vi': 'Ăn rau củ tươi rất tốt cho sức khỏe.'
    },
    'students': {
        'word': 'students',
        'ipa': '/ˈstuː.dənts/',
        'pos': 'noun',
        'meaning_vi': 'học sinh, sinh viên',
        'example_sentence': 'The students are preparing for their final exams.',
        'example_vi': 'Các học sinh đang chuẩn bị cho kỳ thi cuối kỳ.'
    },
    'dramatically': {
        'word': 'dramatically',
        'ipa': '/drəˈmæt.ɪ.kəl.i/',
        'pos': 'adverb',
        'meaning_vi': 'một cách đáng kể, đột ngột, sâu sắc',
        'example_sentence': 'Prices increased dramatically this month.',
        'example_vi': 'Giá cả đã tăng một cách đáng kể trong tháng này.'
    },
    'preheat': {
        'word': 'preheat',
        'ipa': '/ˌpriːˈhiːt/',
        'pos': 'verb',
        'meaning_vi': 'làm nóng trước, bật lò trước',
        'example_sentence': 'Preheat the oven to 180 degrees before baking.',
        'example_vi': 'Làm nóng lò nướng trước ở 180 độ trước khi nướng bánh.'
    },
    'bought': {
        'word': 'bought',
        'ipa': '/bɔːt/',
        'pos': 'verb',
        'meaning_vi': 'đã mua (quá khứ và phân từ hai của buy)',
        'example_sentence': 'She bought a new laptop yesterday.',
        'example_vi': 'Cô ấy đã mua một chiếc máy tính xách tay mới hôm qua.'
    },
    'meticulously': {
        'word': 'meticulously',
        'ipa': '/məˈtɪk.jə.ləs.li/',
        'pos': 'adverb',
        'meaning_vi': 'một cách tỉ mỉ, kỹ lưỡng',
        'example_sentence': 'She approached the task meticulously to ensure the highest quality.',
        'example_vi': 'Cô ấy đã tiếp cận công việc một cách tỉ mỉ để đảm bảo chất lượng cao nhất.'
    },
    'studies': {
        'word': 'studies',
        'ipa': '/ˈstʌd.iz/',
        'pos': 'verb',
        'meaning_vi': 'nghiên cứu, học tập (dạng số ít của study)',
        'example_sentence': 'He studies computer science at the university.',
        'example_vi': 'Anh ấy học ngành khoa học máy tính tại trường đại học.'
    },
    'networking': {
        'word': 'networking',
        'ipa': '/ˈnet.wɜː.kɪŋ/',
        'pos': 'noun',
        'meaning_vi': 'kết nối mạng lưới; hệ thống mạng máy tính',
        'example_sentence': 'Social networking has transformed how people interact.',
        'example_vi': 'Mạng xã hội đã thay đổi cách mọi người tương tác với nhau.'
    },
    'timid': {
        'word': 'timid',
        'ipa': '/ˈtɪm.ɪd/',
        'pos': 'adjective',
        'meaning_vi': 'nhút nhát, e dè, bẽn lẽn',
        'example_sentence': 'The timid child hid behind her mother.',
        'example_vi': 'Đứa trẻ nhút nhát nấp sau lưng mẹ.'
    },
    'fearful': {
        'word': 'fearful',
        'ipa': '/ˈfɪə.fəl/',
        'pos': 'adjective',
        'meaning_vi': 'sợ hãi, lo sợ, đáng sợ',
        'example_sentence': 'She was fearful of what might happen.',
        'example_vi': 'Cô ấy lo sợ về những gì có thể xảy ra.'
    },
    'bold': {
        'word': 'bold',
        'ipa': '/bəʊld/',
        'pos': 'adjective',
        'meaning_vi': 'dũng cảm, táo bạo, gan dạ',
        'example_sentence': 'It was a bold decision to start a new company.',
        'example_vi': 'Đó là một quyết định táo bạo khi khởi nghiệp công ty mới.'
    },
    'gallant': {
        'word': 'gallant',
        'ipa': '/ˈɡæl.ənt/',
        'pos': 'adjective',
        'meaning_vi': 'dũng cảm, anh dũng, hào hiệp',
        'example_sentence': 'He made a gallant effort to save the drowning person.',
        'example_vi': 'Anh ấy đã nỗ lực anh dũng để cứu người đuối nước.'
    },
    'valiant': {
        'word': 'valiant',
        'ipa': '/ˈvæl.i.ənt/',
        'pos': 'adjective',
        'meaning_vi': 'dũng cảm, quả cảm',
        'example_sentence': 'The firefighters made a valiant attempt to put out the blaze.',
        'example_vi': 'Các chiến sĩ cứu hỏa đã quả cảm dập tắt đám cháy.'
    },
    'intrepid': {
        'word': 'intrepid',
        'ipa': '/ɪnˈtrep.ɪd/',
        'pos': 'adjective',
        'meaning_vi': 'gan dạ, dũng cảm, không sợ hãi',
        'example_sentence': 'An intrepid explorer ventured into the jungle.',
        'example_vi': 'Một nhà thám hiểm gan dạ đã dấn thân vào rừng nhiệt đới.'
    },
    'dauntless': {
        'word': 'dauntless',
        'ipa': '/ˈdɔːnt.ləs/',
        'pos': 'adjective',
        'meaning_vi': 'kiên cường, bất khuất, dũng cảm',
        'example_sentence': 'She had a dauntless spirit and never gave up.',
        'example_vi': 'Cô ấy có một tinh thần kiên cường và không bao giờ bỏ cuộc.'
    },
    'plucky': {
        'word': 'plucky',
        'ipa': '/ˈplʌk.i/',
        'pos': 'adjective',
        'meaning_vi': 'gan dạ, can trường',
        'example_sentence': 'The plucky youngster fought back against all odds.',
        'example_vi': 'Cậu thiếu niên can trường đã chiến đấu bất chấp mọi khó khăn.'
    },
    'faint-hearted': {
        'word': 'faint-hearted',
        'ipa': '/ˌfeɪntˈhɑː.tɪd/',
        'pos': 'adjective',
        'meaning_vi': 'nhút nhát, yếu bóng vía',
        'example_sentence': 'This thrilling roller coaster is not for the faint-hearted.',
        'example_vi': 'Tàu lượn siêu tốc ly kỳ này không dành cho những người yếu bóng vía.'
    },
    'craven': {
        'word': 'craven',
        'ipa': '/ˈkreɪ.vən/',
        'pos': 'adjective',
        'meaning_vi': 'hèn nhát, nhu nhược',
        'example_sentence': 'His craven behavior disappointed all of his supporters.',
        'example_vi': 'Hành vi hèn nhát của anh ta đã làm thất vọng tất cả những người ủng hộ.'
    },
    'cowardly': {
        'word': 'cowardly',
        'ipa': '/ˈkaʊ.əd.li/',
        'pos': 'adjective',
        'meaning_vi': 'nhát gan, hèn nhát',
        'example_sentence': 'Running away from the problem is a cowardly act.',
        'example_vi': 'Chạy trốn vấn đề là một hành động hèn nhát.'
    },
    'brave': {
        'word': 'brave',
        'ipa': '/breɪv/',
        'pos': 'adjective',
        'meaning_vi': 'dũng cảm, can đảm',
        'example_sentence': 'The brave soldier protected his comrades.',
        'example_vi': 'Người lính dũng cảm đã bảo vệ các đồng đội của mình.'
    },
    'serendipitous': {
        'word': 'serendipitous',
        'ipa': '/ˌser.ənˈdɪp.ə.təs/',
        'pos': 'adjective',
        'meaning_vi': 'tình cờ may mắn, ngẫu nhiên gặp may',
        'example_sentence': 'Their meeting was entirely serendipitous.',
        'example_vi': 'Cuộc gặp gỡ của họ hoàn toàn là tình cờ may mắn.'
    },
    'mitigate': {
        'word': 'mitigate',
        'ipa': '/ˈmɪt.ɪ.ɡeɪt/',
        'pos': 'verb',
        'meaning_vi': 'giảm nhẹ, làm dịu bớt',
        'example_sentence': 'Measures were taken to mitigate the risks.',
        'example_vi': 'Các biện pháp đã được thực hiện để giảm thiểu rủi ro.'
    },
    'obfuscate': {
        'word': 'obfuscate',
        'ipa': '/ˈɒb.fʌs.keɪt/',
        'pos': 'verb',
        'meaning_vi': 'làm khó hiểu, làm mù mờ, gây bối rối',
        'example_sentence': 'Do not use complex jargon to obfuscate the truth.',
        'example_vi': 'Đừng dùng thuật ngữ phức tạp để làm lu mờ sự thật.'
    },
    'procrastinate': {
        'word': 'procrastinate',
        'ipa': '/prəˈkræs.tɪ.neɪt/',
        'pos': 'verb',
        'meaning_vi': 'trì hoãn, chần chừ',
        'example_sentence': 'It is easy to procrastinate when faced with a difficult task.',
        'example_vi': 'Rất dễ trì hoãn khi đối mặt với một nhiệm vụ khó khăn.'
    },
    'reverberate': {
        'word': 'reverberate',
        'ipa': '/rɪˈvɜː.bər.eɪt/',
        'pos': 'verb',
        'meaning_vi': 'dội lại, vang vọng, chấn động',
        'example_sentence': 'The music reverberated through the hall.',
        'example_vi': 'Âm nhạc vang vọng khắp khán phòng.'
    },
    'cacophony': {
        'word': 'cacophony',
        'ipa': '/kəˈkɒf.ə.ni/',
        'pos': 'noun',
        'meaning_vi': 'âm thanh chói tai, tạp âm hỗn loạn',
        'example_sentence': 'A cacophony of car horns filled the city street.',
        'example_vi': 'Âm thanh chói tai của còi xe tràn ngập đường phố.'
    },
    'plethora': {
        'word': 'plethora',
        'ipa': '/ˈpleθ.ər.ə/',
        'pos': 'noun',
        'meaning_vi': 'sự dư thừa, trạng thái quá nhiều',
        'example_sentence': 'The library offers a plethora of books.',
        'example_vi': 'Thư viện cung cấp vô số sách vở phong phú.'
    },
    'anachronism': {
        'word': 'anachronism',
        'ipa': '/əˈnæk.rə.nɪ.zəm/',
        'pos': 'noun',
        'meaning_vi': 'sự lỗi thời, sự sai niên đại',
        'example_sentence': 'Using a typewriter today seems like an anachronism.',
        'example_vi': 'Dùng máy đánh chữ ngày nay có vẻ như một sự lỗi thời.'
    },
    'paradigm': {
        'word': 'paradigm',
        'ipa': '/ˈpær.ə.daɪm/',
        'pos': 'noun',
        'meaning_vi': 'mô hình, khuôn mẫu chuẩn mực',
        'example_sentence': 'The invention sparked a new paradigm in technology.',
        'example_vi': 'Phát minh này đã mở ra một khuôn mẫu mới trong công nghệ.'
    },
    'sycophant': {
        'word': 'sycophant',
        'ipa': '/ˈsɪk.ə.fænt/',
        'pos': 'noun',
        'meaning_vi': 'kẻ nịnh hót, kẻ bợ đỡ',
        'example_sentence': 'He was surrounded by sycophants who praised everything he did.',
        'example_vi': 'Anh ta bị bao quanh bởi những kẻ nịnh hót ca ngợi mọi điều anh ta làm.'
    },
    'ubiquitous': {
        'word': 'ubiquitous',
        'ipa': '/juːˈbɪk.wɪ.təs/',
        'pos': 'adjective',
        'meaning_vi': 'có mặt khắp nơi, phổ biến ở mọi nơi',
        'example_sentence': 'Smartphones have become ubiquitous in modern life.',
        'example_vi': 'Điện thoại thông minh đã trở nên phổ biến ở khắp mọi nơi trong đời sống hiện đại.'
    },
    'ephemeral': {
        'word': 'ephemeral',
        'ipa': '/ɪˈfem.ər.əl/',
        'pos': 'adjective',
        'meaning_vi': 'phù du, sớm nở tối tàn, ngắn ngủi',
        'example_sentence': 'Fame in the digital age can be ephemeral.',
        'example_vi': 'Danh vọng trong thời đại số có thể chỉ là phù du ngắn ngủi.'
    },
    'quixotic': {
        'word': 'quixotic',
        'ipa': '/kwɪkˈsɒt.ɪk/',
        'pos': 'adjective',
        'meaning_vi': 'hão huyền, viển vông, nghĩa hiệp thái quá',
        'example_sentence': 'He launched a quixotic quest to change the world overnight.',
        'example_vi': 'Anh ấy bắt đầu một cuộc tìm kiếm viển vông nhằm thay đổi thế giới chỉ sau một đêm.'
    },
    'surreptitious': {
        'word': 'surreptitious',
        'ipa': '/ˌsʌr.əpˈtɪʃ.əs/',
        'pos': 'adjective',
        'meaning_vi': 'lén lút, vụng trộm, bí mật',
        'example_sentence': 'She took a surreptitious glance at her watch.',
        'example_vi': 'Cô ấy lén liếc nhìn đồng hồ của mình.'
    },
    'equivocal': {
        'word': 'equivocal',
        'ipa': '/ɪˈkwɪv.ə.kəl/',
        'pos': 'adjective',
        'meaning_vi': 'mập mờ, nước đôi, hai nghĩa',
        'example_sentence': 'His answer was equivocal and caused confusion.',
        'example_vi': 'Câu trả lời của anh ấy rất mập mờ và gây ra sự bối rối.'
    },
    'sagacious': {
        'word': 'sagacious',
        'ipa': '/səˈɡeɪ.ʃəs/',
        'pos': 'adjective',
        'meaning_vi': 'thông thái, khôn ngoan, mẫn tiệp',
        'example_sentence': 'The sagacious leader made a prudent decision.',
        'example_vi': 'Nhà lãnh đạo khôn ngoan đã đưa ra một quyết định thận trọng.'
    },
    'garrulous': {
        'word': 'garrulous',
        'ipa': '/ˈɡær.əl.əs/',
        'pos': 'adjective',
        'meaning_vi': 'ba hoa, lắm lời, liến thoắng',
        'example_sentence': 'The garrulous neighbor kept talking for hours.',
        'example_vi': 'Người hàng xóm lắm lời đã nói chuyện suốt hàng giờ.'
    },
    'reticent': {
        'word': 'reticent',
        'ipa': '/ˈret.ɪ.sənt/',
        'pos': 'adjective',
        'meaning_vi': 'kín đáo, dè dặt, ít nói',
        'example_sentence': 'He was reticent about his personal life.',
        'example_vi': 'Anh ấy rất kín đáo về cuộc sống cá nhân của mình.'
    },
    'vindicate': {
        'word': 'vindicate',
        'ipa': '/ˈvɪn.dɪ.keɪt/',
        'pos': 'verb',
        'meaning_vi': 'minh oan, chứng minh đúng đắn',
        'example_sentence': 'New evidence will vindicate his claims.',
        'example_vi': 'Bằng chứng mới sẽ chứng minh các tuyên bố của anh ấy là đúng đắn.'
    },
}

# ---------------------------------------------------------------------------
# Inflected Forms Accurate POS & Meaning Map (Checked before raw SQLite lookup)
# ---------------------------------------------------------------------------
INFLECTED_FORMS_MAP: Dict[str, Dict[str, Any]] = {
    'went': {
        'word': 'went',
        'ipa': '/went/',
        'pos': 'verb',
        'meaning_vi': 'đã đi (quá khứ của go)',
        'example_sentence': 'They went to the park yesterday.',
        'example_vi': 'Họ đã đi công viên hôm qua.'
    },
    'ran': {
        'word': 'ran',
        'ipa': '/ræn/',
        'pos': 'verb',
        'meaning_vi': 'đã chạy (quá khứ của run)',
        'example_sentence': 'He ran five miles this morning.',
        'example_vi': 'Anh ấy đã chạy 5 dặm sáng nay.'
    },
    'walked': {
        'word': 'walked',
        'ipa': '/wɔːkt/',
        'pos': 'verb',
        'meaning_vi': 'đã đi bộ, bước đi',
        'example_sentence': 'We walked along the beach at sunset.',
        'example_vi': 'Chúng tôi đã đi bộ dọc bãi biển lúc hoàng hôn.'
    },
    'tried': {
        'word': 'tried',
        'ipa': '/traɪd/',
        'pos': 'verb',
        'meaning_vi': 'đã cố gắng, đã thử',
        'example_sentence': 'She tried her best to solve the problem.',
        'example_vi': 'Cô ấy đã cố gắng hết sức để giải quyết vấn đề.'
    },
    'decided': {
        'word': 'decided',
        'ipa': '/dɪˈsaɪ.dɪd/',
        'pos': 'verb',
        'meaning_vi': 'đã quyết định, lựa chọn',
        'example_sentence': 'He decided to study computer science.',
        'example_vi': 'Anh ấy đã quyết định theo học ngành khoa học máy tính.'
    },
    'played': {
        'word': 'played',
        'ipa': '/pleɪd/',
        'pos': 'verb',
        'meaning_vi': 'đã chơi, biểu diễn',
        'example_sentence': 'The children played soccer in the yard.',
        'example_vi': 'Những đứa trẻ đã chơi bóng đá trong sân.'
    },
    'harvested': {
        'word': 'harvested',
        'ipa': '/ˈhɑːr.vɪ.stɪd/',
        'pos': 'verb',
        'meaning_vi': 'đã thu hoạch, gặt hái',
        'example_sentence': 'Farmers harvested the wheat before the storm.',
        'example_vi': 'Những người nông dân đã thu hoạch lúa mì trước cơn bão.'
    },
    'transformed': {
        'word': 'transformed',
        'ipa': '/trænsˈfɔːrmd/',
        'pos': 'verb',
        'meaning_vi': 'đã biến đổi, chuyển đổi',
        'example_sentence': 'Technology transformed the way we communicate.',
        'example_vi': 'Công nghệ đã biến đổi cách chúng ta giao tiếp.'
    },
    'wondered': {
        'word': 'wondered',
        'ipa': '/ˈwʌn.dərd/',
        'pos': 'verb',
        'meaning_vi': 'đã tự hỏi, băn khoăn',
        'example_sentence': 'She wondered what would happen next.',
        'example_vi': 'Cô ấy đã tự hỏi điều gì sẽ xảy ra tiếp theo.'
    },
    'saying': {
        'word': 'saying',
        'ipa': '/ˈseɪ.ɪŋ/',
        'pos': 'verb',
        'meaning_vi': 'đang nói; lời nói, ngạn ngữ',
        'example_sentence': 'What are you saying about this issue?',
        'example_vi': 'Bạn đang nói gì về vấn đề này?'
    },
    'lying': {
        'word': 'lying',
        'ipa': '/ˈlaɪ.ɪŋ/',
        'pos': 'verb',
        'meaning_vi': 'đang nằm; nói dối',
        'example_sentence': 'He was lying on the grass reading a book.',
        'example_vi': 'Anh ấy đang nằm trên bãi cỏ đọc sách.'
    },
    'happier': {
        'word': 'happier',
        'ipa': '/ˈhæp.i.ər/',
        'pos': 'adjective',
        'meaning_vi': 'vui vẻ hơn, hạnh phúc hơn',
        'example_sentence': 'She looks much happier now in her new job.',
        'example_vi': 'Cô ấy trông vui vẻ hơn nhiều trong công việc mới.'
    },
    'children': {
        'word': 'children',
        'ipa': '/ˈtʃɪl.drən/',
        'pos': 'noun',
        'meaning_vi': 'trẻ em, con cái (số nhiều của child)',
        'example_sentence': 'The children are playing happily in the garden.',
        'example_vi': 'Những đứa trẻ đang chơi đùa vui vẻ trong vườn.'
    },
}

# ---------------------------------------------------------------------------
# Curated High-Frequency Hyphenated Compound Words Map
# ---------------------------------------------------------------------------
COMPOUND_WORDS_MAP: Dict[str, Dict[str, Any]] = {
    'cutting-edge': {
        'word': 'cutting-edge',
        'pos': 'adjective',
        'meaning_vi': 'tiên tiến, hiện đại bậc nhất, mũi nhọn (công nghệ)',
        'ipa': '/ˈkʌt.ɪŋ.edʒ/',
        'example_sentence': 'The company develops cutting-edge artificial intelligence solutions.',
        'example_vi': 'Công ty phát triển các giải pháp trí tuệ nhân tạo tiên tiến bậc nhất.'
    },
    'well-known': {
        'word': 'well-known',
        'pos': 'adjective',
        'meaning_vi': 'nổi tiếng, được biết đến rộng rãi',
        'ipa': '/ˌwel ˈnəʊn/',
        'example_sentence': 'She is a well-known researcher in natural language processing.',
        'example_vi': 'Cô ấy là một nhà nghiên cứu nổi tiếng trong lĩnh vực xử lý ngôn ngữ tự nhiên.'
    },
    'state-of-the-art': {
        'word': 'state-of-the-art',
        'pos': 'adjective',
        'meaning_vi': 'tân tiến, hiện đại nhất, đạt trình độ kỹ thuật cao nhất',
        'ipa': '/ˌsteɪt.əv.ðiː ˈɑːt/',
        'example_sentence': 'The laboratory is equipped with state-of-the-art technology.',
        'example_vi': 'Phòng thí nghiệm được trang bị công nghệ tân tiến nhất.'
    },
    'break-through': {
        'word': 'break-through',
        'pos': 'noun',
        'meaning_vi': 'bước đột phá, phát minh quan trọng',
        'ipa': '/ˈbreɪk.θruː/',
        'example_sentence': 'Scientists made a major breakthrough in cancer treatment.',
        'example_vi': 'Các nhà khoa học đã tạo ra bước đột phá lớn trong điều trị ung thư.'
    },
    'breakthrough': {
        'word': 'breakthrough',
        'pos': 'noun',
        'meaning_vi': 'bước đột phá, phát minh quan trọng',
        'ipa': '/ˈbreɪk.θruː/',
        'example_sentence': 'Scientists made a major breakthrough in cancer treatment.',
        'example_vi': 'Các nhà khoa học đã tạo ra bước đột phá lớn trong điều trị ung thư.'
    },
    'user-friendly': {
        'word': 'user-friendly',
        'pos': 'adjective',
        'meaning_vi': 'thân thiện với người dùng, dễ sử dụng',
        'ipa': '/ˌjuː.zəˈfrend.li/',
        'example_sentence': 'The software has a clean and user-friendly interface.',
        'example_vi': 'Phần mềm có giao diện gọn gàng và thân thiện với người dùng.'
    },
    'cost-effective': {
        'word': 'cost-effective',
        'pos': 'adjective',
        'meaning_vi': 'hiệu quả về chi phí, tiết kiệm, sinh lợi tốt',
        'ipa': '/ˌkɒst.ɪˈfek.tɪv/',
        'example_sentence': 'Solar energy is becoming increasingly cost-effective.',
        'example_vi': 'Năng lượng mặt trời ngày càng trở nên hiệu quả về mặt chi phí.'
    },
    'time-consuming': {
        'word': 'time-consuming',
        'pos': 'adjective',
        'meaning_vi': 'tốn nhiều thời gian, mất thì giờ',
        'ipa': '/ˈtaɪm.kənˌsjuː.mɪŋ/',
        'example_sentence': 'Manual data entry is a tedious and time-consuming process.',
        'example_vi': 'Nhập liệu thủ công là một quá trình tẻ nhạt và tốn thời gian.'
    },
    'open-source': {
        'word': 'open-source',
        'pos': 'adjective',
        'meaning_vi': 'mã nguồn mở (phần mềm)',
        'ipa': '/ˌəʊ.pən ˈsɔːs/',
        'example_sentence': 'Linux is the most famous open-source operating system.',
        'example_vi': 'Linux là hệ điều hành mã nguồn mở nổi tiếng nhất.'
    },
    'real-time': {
        'word': 'real-time',
        'pos': 'adjective',
        'meaning_vi': 'thời gian thực, diễn ra tức thì',
        'ipa': '/ˌrɪəl ˈtaɪm/',
        'example_sentence': 'The dashboard provides real-time traffic updates.',
        'example_vi': 'Bảng điều khiển cung cấp cập nhật giao thông theo thời gian thực.'
    },
    'high-tech': {
        'word': 'high-tech',
        'pos': 'adjective',
        'meaning_vi': 'công nghệ cao, kỹ thuật tiên tiến',
        'ipa': '/ˌhaɪ ˈtek/',
        'example_sentence': 'The city is attracting many high-tech industries.',
        'example_vi': 'Thành phố đang thu hút nhiều ngành công nghiệp công nghệ cao.'
    },
    'eco-friendly': {
        'word': 'eco-friendly',
        'pos': 'adjective',
        'meaning_vi': 'thân thiện với môi trường, sinh thái',
        'ipa': '/ˌiː.kəʊˈfrend.li/',
        'example_sentence': 'They use eco-friendly packaging made from recycled paper.',
        'example_vi': 'Họ sử dụng bao bì thân thiện với môi trường làm từ giấy tái chế.'
    },
    'decision-making': {
        'word': 'decision-making',
        'pos': 'noun',
        'meaning_vi': 'quá trình đưa ra quyết định',
        'ipa': '/dɪˈsɪʒ.ənˌmeɪ.kɪŋ/',
        'example_sentence': 'Critical thinking is essential for effective decision-making.',
        'example_vi': 'Tư duy phản biện là yếu tố thiết yếu để đưa ra quyết định hiệu quả.'
    },
    'problem-solving': {
        'word': 'problem-solving',
        'pos': 'noun',
        'meaning_vi': 'kỹ năng giải quyết vấn đề',
        'ipa': '/ˈprɒb.ləmˌsɒl.vɪŋ/',
        'example_sentence': 'Engineers require strong problem-solving capabilities.',
        'example_vi': 'Các kỹ sư cần có năng lực giải quyết vấn đề vững vàng.'
    },
    'world-class': {
        'word': 'world-class',
        'pos': 'adjective',
        'meaning_vi': 'đẳng cấp thế giới, tầm cỡ quốc tế',
        'ipa': '/ˌwɜːld ˈklɑːs/',
        'example_sentence': 'The university offers world-class education and research facilities.',
        'example_vi': 'Trường đại học cung cấp cơ sở vật chất giảng dạy và nghiên cứu đẳng cấp thế giới.'
    },
    'fast-paced': {
        'word': 'fast-paced',
        'pos': 'adjective',
        'meaning_vi': 'nhịp độ nhanh, sôi động, biến đổi không ngừng',
        'ipa': '/ˌfɑːst ˈpeɪst/',
        'example_sentence': 'Working in a fast-paced environment requires adaptability.',
        'example_vi': 'Làm việc trong môi trường nhịp độ nhanh đòi hỏi khả năng thích ứng cao.'
    },
    'hands-on': {
        'word': 'hands-on',
        'pos': 'adjective',
        'meaning_vi': 'thực hành, thực tế, trực tiếp tham gia',
        'ipa': '/ˌhændz ˈɒn/',
        'example_sentence': 'The course provides hands-on experience in machine learning.',
        'example_vi': 'Khóa học cung cấp trải nghiệm thực hành trực tiếp về học máy.'
    },
    'thought-provoking': {
        'word': 'thought-provoking',
        'pos': 'adjective',
        'meaning_vi': 'gợi nhiều suy nghĩ, kích thích tư duy',
        'ipa': '/ˈθɔːt.prəˌvəʊ.kɪŋ/',
        'example_sentence': 'It was a thought-provoking documentary about future AI.',
        'example_vi': 'Đó là một bộ phim tài liệu gợi nhiều suy nghĩ về tương lai của AI.'
    },
    'long-term': {
        'word': 'long-term',
        'pos': 'adjective',
        'meaning_vi': 'dài hạn, lâu dài',
        'ipa': '/ˌlɒŋ ˈtɜːm/',
        'example_sentence': 'We need a long-term strategy for sustainable growth.',
        'example_vi': 'Chúng ta cần một chiến lược dài hạn cho sự tăng trưởng bền vững.'
    },
    'short-term': {
        'word': 'short-term',
        'pos': 'adjective',
        'meaning_vi': 'ngắn hạn, tạm thời',
        'ipa': '/ˌʃɔːt ˈtɜːm/',
        'example_sentence': 'The government introduced short-term relief measures.',
        'example_vi': 'Chính phủ đã đưa ra các biện pháp cứu trợ ngắn hạn.'
    },
    'broad-minded': {
        'word': 'broad-minded',
        'pos': 'adjective',
        'meaning_vi': 'khoáng đạt, cởi mở, không hẹp hòi',
        'ipa': '/ˌbrɔːdˈmaɪn.dɪd/',
        'example_sentence': 'He is a broad-minded leader who welcomes diverse opinions.',
        'example_vi': 'Ông là một nhà lãnh đạo có tầm nhìn cởi mở, luôn hoan nghênh các ý kiến đa dạng.'
    },
    'narrow-minded': {
        'word': 'narrow-minded',
        'pos': 'adjective',
        'meaning_vi': 'hẹp hòi, thiển cận, bảo thủ',
        'ipa': '/ˌnær.əʊˈmaɪn.dɪd/',
        'example_sentence': 'Refusing to listen to other views is narrow-minded.',
        'example_vi': 'Từ chối lắng nghe các quan điểm khác là biểu hiện của sự hẹp hòi.'
    },
    'self-esteem': {
        'word': 'self-esteem',
        'pos': 'noun',
        'meaning_vi': 'lòng tự trọng, niềm tin vào giá trị bản thân',
        'ipa': '/ˌself.ɪˈstiːm/',
        'example_sentence': 'Regular achievements boost students\' self-esteem.',
        'example_vi': 'Những thành tích đều đặn giúp củng cố lòng tự trọng của học sinh.'
    },
    'self-confidence': {
        'word': 'self-confidence',
        'pos': 'noun',
        'meaning_vi': 'sự tự tin vào bản thân',
        'ipa': '/ˌselfˈkɒn.fɪ.dəns/',
        'example_sentence': 'Self-confidence comes from preparation and practice.',
        'example_vi': 'Sự tự tin vào bản thân đến từ quá trình chuẩn bị và luyện tập.'
    },
}

# ---------------------------------------------------------------------------
# Comprehensive Irregular Inflections (Verbs, Plurals, Comparatives)
# ---------------------------------------------------------------------------
IRREGULAR_LEMMAS: Dict[str, str] = {
    # Verbs
    'went': 'go', 'gone': 'go', 'goes': 'go',
    'saw': 'see', 'seen': 'see', 'sees': 'see',
    'did': 'do', 'done': 'do', 'does': 'do',
    'had': 'have', 'has': 'have',
    'was': 'be', 'were': 'be', 'been': 'be', 'am': 'be', 'is': 'be', 'are': 'be',
    'said': 'say', 'says': 'say',
    'made': 'make', 'makes': 'make',
    'took': 'take', 'taken': 'take', 'takes': 'take',
    'came': 'come', 'comes': 'come',
    'gave': 'give', 'given': 'give', 'gives': 'give',
    'knew': 'know', 'known': 'know', 'knows': 'know',
    'thought': 'think', 'thinks': 'think',
    'told': 'tell', 'tells': 'tell',
    'became': 'become', 'becomes': 'become',
    'left': 'leave', 'leaves': 'leave',
    'felt': 'feel', 'feels': 'feel',
    'put': 'put', 'puts': 'put',
    'brought': 'bring', 'brings': 'bring',
    'began': 'begin', 'begun': 'begin', 'begins': 'begin',
    'kept': 'keep', 'keeps': 'keep',
    'held': 'hold', 'holds': 'hold',
    'wrote': 'write', 'written': 'write', 'writes': 'write',
    'stood': 'stand', 'stands': 'stand',
    'heard': 'hear', 'hears': 'hear',
    'let': 'let', 'lets': 'let',
    'meant': 'mean', 'means': 'mean',
    'set': 'set', 'sets': 'set',
    'met': 'meet', 'meets': 'meet',
    'ran': 'run', 'runs': 'run',
    'paid': 'pay', 'pays': 'pay',
    'sat': 'sit', 'sits': 'sit',
    'spoke': 'speak', 'spoken': 'speak', 'speaks': 'speak',
    'lay': 'lie', 'lain': 'lie', 'lies': 'lie',
    'led': 'lead', 'leads': 'lead',
    'grew': 'grow', 'grown': 'grow', 'grows': 'grow',
    'lost': 'lose', 'loses': 'lose',
    'fell': 'fall', 'fallen': 'fall', 'falls': 'fall',
    'sent': 'send', 'sends': 'send',
    'built': 'build', 'builds': 'build',
    'understood': 'understand', 'understands': 'understand',
    'drew': 'draw', 'drawn': 'draw', 'draws': 'draw',
    'broke': 'break', 'broken': 'break', 'breaks': 'break',
    'spent': 'spend', 'spends': 'spend',
    'rose': 'rise', 'risen': 'rise', 'rises': 'rise',
    'drove': 'drive', 'driven': 'drive', 'drives': 'drive',
    'bought': 'buy', 'buys': 'buy',
    'wore': 'wear', 'worn': 'wear', 'wears': 'wear',
    'chose': 'choose', 'chosen': 'choose', 'chooses': 'choose',
    'sought': 'seek', 'seeks': 'seek',
    'caught': 'catch', 'catches': 'catch',
    'dealt': 'deal', 'deals': 'deal',
    'won': 'win', 'wins': 'win',
    'forgot': 'forget', 'forgotten': 'forget', 'forgets': 'forget',
    'hung': 'hang', 'hangs': 'hang',
    'shot': 'shoot', 'shoots': 'shoot',
    'fed': 'feed', 'feeds': 'feed',
    'hid': 'hide', 'hidden': 'hide', 'hides': 'hide',
    'swam': 'swim', 'swum': 'swim', 'swims': 'swim',
    'threw': 'throw', 'thrown': 'throw', 'throws': 'throw',
    'flew': 'fly', 'flown': 'fly', 'flies': 'fly',
    'drank': 'drink', 'drunk': 'drink', 'drinks': 'drink',
    'sang': 'sing', 'sung': 'sing', 'sings': 'sing',
    'slept': 'sleep', 'sleeps': 'sleep',
    'rode': 'ride', 'ridden': 'ride', 'rides': 'ride',
    'struck': 'strike', 'stricken': 'strike', 'strikes': 'strike',
    'froze': 'freeze', 'frozen': 'freeze', 'freezes': 'freeze',
    'woke': 'wake', 'woken': 'wake', 'wakes': 'wake',
    'shook': 'shake', 'shaken': 'shake', 'shakes': 'shake',
    'swept': 'sweep', 'sweeps': 'sweep',
    'lent': 'lend', 'lends': 'lend',
    'shone': 'shine', 'shines': 'shine',
    'bent': 'bend', 'bends': 'bend',
    'burnt': 'burn', 'burns': 'burn',
    'dreamt': 'dream', 'dreams': 'dream',
    'learnt': 'learn', 'learns': 'learn',
    'lit': 'light', 'lights': 'light',
    'slid': 'slide', 'slides': 'slide',
    'tore': 'tear', 'torn': 'tear', 'tears': 'tear',
    'wound': 'wind', 'winds': 'wind',
    'bound': 'bind', 'binds': 'bind',
    'bitten': 'bite', 'bit': 'bite', 'bites': 'bite',
    'blown': 'blow', 'blew': 'blow', 'blows': 'blow',
    'shrunk': 'shrink', 'shrank': 'shrink', 'shrinks': 'shrink',
    'sunk': 'sink', 'sank': 'sink', 'sinks': 'sink',
    'eaten': 'eat', 'ate': 'eat', 'eats': 'eat',
    'beaten': 'beat', 'beats': 'beat',
    'forbidden': 'forbid', 'forbade': 'forbid',
    'forgiven': 'forgive', 'forgave': 'forgive', 'forgives': 'forgive',
    'shown': 'show', 'shows': 'show',
    'trodden': 'tread', 'trod': 'tread',

    # Plurals
    'children': 'child',
    'men': 'man',
    'women': 'woman',
    'people': 'person',
    'feet': 'foot',
    'teeth': 'tooth',
    'mice': 'mouse',
    'geese': 'goose',
    'oxen': 'ox',
    'data': 'datum',
    'criteria': 'criterion',
    'phenomena': 'phenomenon',
    'analyses': 'analysis',
    'hypotheses': 'hypothesis',
    'diagnoses': 'diagnosis',
    'theses': 'thesis',
    'crises': 'crisis',
    'bases': 'basis',
    'indices': 'index',
    'matrices': 'matrix',
    'appendices': 'appendix',

    # Comparatives / Superlatives
    'better': 'good',
    'best': 'good',
    'worse': 'bad',
    'worst': 'bad',
    'more': 'many',
    'most': 'many',
    'less': 'little',
    'least': 'little',
    'further': 'far',
    'furthest': 'far',
    'farther': 'far',
    'farthest': 'far',
    'elder': 'old',
    'eldest': 'old',
}

def get_db_connection() -> Optional[sqlite3.Connection]:
    """Lấy kết nối SQLite chỉ đọc cho thread hiện tại với bộ nhớ đệm RAM tối đa."""
    if not os.path.exists(DICT_DB_PATH):
        return None

    conn = getattr(_local, "dict_conn", None)
    if conn is None:
        try:
            uri = f"file:{os.path.abspath(DICT_DB_PATH)}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, check_same_thread=False, timeout=5.0)
            conn.execute("PRAGMA query_only = ON")
            conn.execute("PRAGMA mmap_size = 268435456")  # 256MB Memory Map
            conn.execute("PRAGMA cache_size = -8000")     # 8MB RAM Page Cache
            conn.execute("PRAGMA temp_store = MEMORY")
            _local.dict_conn = conn
        except Exception as e:
            logger.error(f"Failed to open dict_av.db: {e}")
            return None
    return conn

def clean_vietnamese_meaning(
    desc: Optional[str] = None, 
    html_text: Optional[str] = None, 
    fallback_word: str = ""
) -> str:
    """
    Làm sạch nghĩa tiếng Việt triệt để, loại bỏ tiền tố rác, ký tự kỹ thuật,
    thẻ HTML và broken tags, đảm bảo không bao giờ trả về chuỗi rỗng hoặc rác ký tự.
    """
    # Xử lý trường hợp người gọi truyền tham số linh hoạt: clean_vietnamese_meaning(raw_text, fallback)
    if html_text and "<" not in html_text and not fallback_word:
        fallback_word = html_text
        html_text = None

    raw_desc = (desc or "").strip()
    # Loại bỏ triệt để mọi thẻ HTML và closing tag bị vỡ
    raw_desc = re.sub(r'</?[a-zA-Z][^>]*>', '', raw_desc)
    raw_desc = re.sub(r'<[^>]*>', '', raw_desc)

    candidate = ""

    if ":" in raw_desc:
        parts = raw_desc.split(":", 1)
        candidate = parts[1].strip()
    else:
        candidate = raw_desc

    # 1. Loại bỏ các tiền tố rác, ký hiệu kỹ thuật, chú thích ngôn ngữ
    candidate = re.sub(r'</?[a-zA-Z][^>]*>', '', candidate)
    candidate = re.sub(r'<[^>]*>', '', candidate)
    candidate = re.sub(r'^\s*bộm\s*', '', candidate, flags=re.IGNORECASE)
    candidate = re.sub(r'\(Tech\)|\(đ\)|\(d\)|\(t\)|\(p\)|\(v\)|\(n\)|\(a\)|\(lt\)|\(d/đ\)', '', candidate, flags=re.IGNORECASE)
    candidate = re.sub(
        r'\s*\((?:nhiếp ảnh|từ Mỹ,nghĩa Mỹ|thông tục|khẩu ngữ|địa phương|cũ|hiếm|thơ ca|toán học|y học|sinh học|quân sự|hàng hải|thể thao|bất qui tắc|pháp lý)\)\s*', 
        ' ', 
        candidate, 
        flags=re.IGNORECASE
    )
    candidate = re.sub(r'^\s*(?:\([^)]*\)\s*)+', '', candidate)
    candidate = re.sub(r'^[\s\:\;\,\.\-\*\/\\]+', '', candidate)
    candidate = re.sub(r'[\s\:\;\,\.\-\*\/\\]+$', '', candidate)
    candidate = re.sub(r'\s+', ' ', candidate).strip()
    candidate = re.sub(r'</?[a-zA-Z][^>]*>', '', candidate)
    candidate = re.sub(r'<[^>]*>', '', candidate).strip()

    # Khử trùng lặp cụm từ phân tách bởi dấu phẩy (ví dụ: 'phụ thuộc, tuỳ thuộc, tuỳ thuộc' -> 'phụ thuộc, tuỳ thuộc')
    if ',' in candidate:
        subparts = [p.strip() for p in candidate.split(',') if p.strip()]
        dedup_subparts = []
        for sp in subparts:
            if sp.lower() not in [x.lower() for x in dedup_subparts]:
                dedup_subparts.append(sp)
        candidate = ", ".join(dedup_subparts)

    # Nếu candidate có chứa ký tự tiếng Việt chuẩn và không phải là tham chiếu chéo rỗng
    if candidate and VN_CHAR_REGEX.search(candidate) and not candidate.startswith('(như)') and not candidate.startswith('như ') and not candidate.startswith('xem '):
        return candidate

    # 2. Bóc tách nghĩa từ mã HTML nếu candidate rỗng hoặc không có tiếng Việt
    if html_text:
        # 2.1. Tìm các thẻ <li>
        items = re.findall(r'<li>(.*?)(?=<ul|</li>|$)', html_text, re.DOTALL)
        for it in items:
            it_clean = it.strip()
            it_clean = re.sub(r'</?[a-zA-Z][^>]*>', '', it_clean)
            it_clean = re.sub(r'<[^>]*>', '', it_clean)
            it_clean = re.sub(r'^\s*bộm\s*', '', it_clean, flags=re.IGNORECASE)
            it_clean = re.sub(r'\(Tech\)|\(đ\)|\(d\)|\(t\)|\(p\)|\(v\)|\(n\)|\(a\)|\(lt\)|\(d/đ\)', '', it_clean, flags=re.IGNORECASE)
            it_clean = re.sub(
                r'\s*\((?:toán học|từ cổ|nghĩa cổ|cũ|hiếm|pháp lý|quân sự|hàng hải|thông tục|khẩu ngữ)\)\s*',
                ' ',
                it_clean,
                flags=re.IGNORECASE
            )
            it_clean = re.sub(r'^\s*(?:\([^)]*\)\s*)+', '', it_clean)
            it_clean = re.sub(r'^[\s\:\;\,\.\-\*\/\\]+', '', it_clean)
            it_clean = re.sub(r'[\s\:\;\,\.\-\*\/\\]+$', '', it_clean)
            it_clean = re.sub(r'\s+', ' ', it_clean).strip()
            it_clean = re.sub(r'</?[a-zA-Z][^>]*>', '', it_clean)
            it_clean = re.sub(r'<[^>]*>', '', it_clean).strip()
            if (it_clean and VN_CHAR_REGEX.search(it_clean) and 
                not it_clean.startswith('to ') and not it_clean.startswith('như ') and not it_clean.startswith('xem ')):
                if ',' in it_clean:
                    parts = [p.strip() for p in it_clean.split(',') if p.strip()]
                    dedup = []
                    for p in parts:
                        if p.lower() not in [x.lower() for x in dedup]:
                            dedup.append(p)
                    it_clean = ', '.join(dedup)
                return it_clean

        # 2.2. Tìm các thẻ <h2> (như: <h2>thời quá khứ của do</h2>)
        h2_items = re.findall(r'<h2>([^<]+)', html_text)
        for h2 in h2_items:
            h2_clean = h2.strip()
            h2_clean = re.sub(r'</?[a-zA-Z][^>]*>', '', h2_clean)
            h2_clean = re.sub(r'<[^>]*>', '', h2_clean)
            h2_clean = re.sub(r'^[\s\:\;\,\.\-\*\/\\]+', '', h2_clean)
            h2_clean = re.sub(r'[\s\:\;\,\.\-\*\/\\]+$', '', h2_clean)
            h2_clean = re.sub(r'\s+', ' ', h2_clean).strip()
            h2_lower = h2_clean.lower()
            is_pos_header = h2_lower in ('mạo từ', 'số từ', 'từ vựng') or any(
                h2_lower == k or h2_lower.startswith(k + ',') for k in POS_MAP
            )
            if h2_clean and not is_pos_header and VN_CHAR_REGEX.search(h2_clean) and not h2_clean.startswith('xem '):
                return h2_clean

    # 3. Nếu candidate có ký tự có nghĩa (dù không có dấu tiếng Việt, ví dụ danh từ vay mượn)
    if candidate and len(candidate) >= 2 and not candidate.startswith('xem ') and not candidate.startswith('như '):
        candidate = re.sub(r'</?[a-zA-Z][^>]*>', '', candidate)
        candidate = re.sub(r'<[^>]*>', '', candidate).strip()
        return candidate

    # 4. Fallback an toàn: không bao giờ trả về chuỗi rỗng
    fb = (fallback_word or "").strip()
    fb = re.sub(r'</?[a-zA-Z][^>]*>', '', fb)
    fb = re.sub(r'<[^>]*>', '', fb).strip()
    return fb or "đang cập nhật nghĩa"

def _extract_pos_meaning_from_html(html_text: Optional[str], target_pos: str) -> Optional[str]:
    """Trích xuất nghĩa tiếng Việt chuẩn theo đúng từ loại mục tiêu (verb, adjective, adverb, noun) từ HTML từ điển."""
    if not html_text:
        return None
    pos_patterns = {
        'verb': [
            r'<h2>(?:(?:ngoại |nội )?động từ|verb)</h2>(.*?)(?=(?:<h2>|$))',
            r'(?:\*|<i>\*</i>|<i>\*)\s*(?:(?:ngoại |nội )?động từ|verb)(.*?)(?=(?:\*|<i>\*|<h2>|$))'
        ],
        'adjective': [
            r'<h2>(?:tính từ|adjective)</h2>(.*?)(?=(?:<h2>|$))',
            r'(?:\*|<i>\*</i>|<i>\*)\s*(?:tính từ|adjective)(.*?)(?=(?:\*|<i>\*|<h2>|$))'
        ],
        'adverb': [
            r'<h2>(?:phó từ|trạng từ|adverb)</h2>(.*?)(?=(?:<h2>|$))',
            r'(?:\*|<i>\*</i>|<i>\*)\s*(?:phó từ|trạng từ|adverb)(.*?)(?=(?:\*|<i>\*|<h2>|$))'
        ],
        'noun': [
            r'<h2>(?:danh từ|noun)</h2>(.*?)(?=(?:<h2>|$))',
            r'(?:\*|<i>\*</i>|<i>\*)\s*(?:danh từ|noun)(.*?)(?=(?:\*|<i>\*|<h2>|$))'
        ],
    }
    pats = pos_patterns.get(target_pos, [])
    for pat in pats:
        m = re.search(pat, html_text, re.IGNORECASE | re.DOTALL)
        if not m:
            continue
        section = m.group(1)
        items = re.findall(r'<li>(.*?)(?=<ul|</li>|$)', section, re.DOTALL)
        for it in items:
            it_clean = it.strip()
            it_clean = re.sub(r'</?[a-zA-Z][^>]*>', '', it_clean)
            it_clean = re.sub(r'<[^>]*>', '', it_clean)
            it_clean = re.sub(r'^\s*\((?:toán học|từ cổ|nghĩa cổ|cũ|hiếm|pháp lý|quân sự|hàng hải)[^)]*\)\s*', '', it_clean, flags=re.IGNORECASE)
            it_clean = re.sub(r'^\s*(?:\([^)]*\)\s*)+', '', it_clean)
            it_clean = re.sub(r'^[\s\:\;\,\.\-\*\/\\]+', '', it_clean)
            it_clean = re.sub(r'[\s\:\;\,\.\-\*\/\\]+$', '', it_clean)
            it_clean = it_clean.strip()
            if it_clean and len(it_clean) > 1 and not it_clean.startswith('xem ') and not it_clean.startswith('như '):
                if ',' in it_clean:
                    parts = [p.strip() for p in it_clean.split(',') if p.strip()]
                    dedup = []
                    for p in parts:
                        if p.lower() not in [x.lower() for x in dedup]:
                            dedup.append(p)
                    it_clean = ', '.join(dedup)
                return it_clean
    return None

def _resolve_reference_target(desc: Optional[str], html_text: Optional[str], current_word: str) -> Optional[str]:
    """
    Trích xuất từ gốc khi mục từ điển là một liên kết tham chiếu:
    Ví dụ: 'went' -> '* xem go', 'did' -> 'thời quá khứ của do', 'alphabetical' -> '-xem alphabetic'
    """
    full_text = f"{desc or ''} {html_text or ''}"
    m = re.search(r'(?:(?:^|[\s\*\-\/\(])xem|(?:^|[\s\*\-\/\(])như|quá khứ của|số nhiều của)\s+([a-zA-Z0-9_\-]+)', full_text, re.IGNORECASE)
    if m:
        target = m.group(1).strip().lower()
        if target and target != current_word.lower() and len(target) > 1:
            return target
    return None

def _clean_definition(
    desc: Optional[str],
    html_text: Optional[str],
    fallback_word: str,
    current_word: str = "",
    target_pos: Optional[str] = None,
    _visited: Optional[Set[str]] = None,
    _depth: int = 0,
) -> Tuple[str, str]:
    """Bóc tách từ loại (POS) và chuẩn hóa nghĩa tiếng Việt, xử lý cả tham chiếu chéo và target_pos."""
    pos = "vocabulary"
    raw_desc = desc or ""

    if target_pos:
        target_norm = target_pos.lower().strip()
        for k, v in POS_MAP.items():
            if k in target_norm:
                pos = v
                break
        if pos == "vocabulary":
            if "adj" in target_norm:
                pos = "adjective"
            elif "adv" in target_norm:
                pos = "adverb"
            elif target_norm in ("verb", "v") or target_norm.startswith("verb"):
                pos = "verb"
            elif target_norm in ("noun", "n") or target_norm.startswith("noun"):
                pos = "noun"
    else:
        # Trích xuất từ loại từ phần mô tả ban đầu
        if ":" in raw_desc:
            parts = raw_desc.split(":", 1)
            raw_pos = parts[0].strip().lower()
            for k, v in POS_MAP.items():
                if k in raw_pos:
                    pos = v
                    break

        # Nếu POS chưa tìm thấy, quét tiếp trong thẻ <h2> hoặc đánh dấu * trong HTML
        if pos == "vocabulary" and html_text:
            for k, v in POS_MAP.items():
                if re.search(r'(?:\*|<h2>)\s*' + k, html_text, re.IGNORECASE):
                    pos = v
                    break

        # Chỉ suy đoán theo hậu tố hình thái khi chưa xác định được POS (pos == "vocabulary")
        if pos == "vocabulary":
            w_lower = (current_word or fallback_word).lower()
            if w_lower.endswith("ly") and len(w_lower) > 3:
                pos = "adverb"
            elif w_lower.endswith("ed") and len(w_lower) > 3:
                pos = "verb"
            elif w_lower.endswith("ing") and len(w_lower) > 4:
                pos = "verb"
            elif (w_lower.endswith("er") or w_lower.endswith("est")) and len(w_lower) > 3:
                pos = "adjective"
            elif w_lower in ('went', 'saw', 'did', 'done', 'taken', 'bought', 'made', 'said', 'told', 'ran', 'gave', 'came'):
                pos = "verb"
            elif w_lower in ('children', 'teeth', 'feet', 'mice', 'geese', 'men', 'women', 'people'):
                pos = "noun"

    # Nếu POS là verb/adjective/adverb/noun, ưu tiên lấy nghĩa chuẩn theo đúng POS đó từ HTML (tránh nghĩa danh từ/toán học)
    clean = ""
    if pos in ("verb", "adjective", "adverb", "noun") and html_text:
        pos_meaning = _extract_pos_meaning_from_html(html_text, pos)
        if pos_meaning:
            clean = clean_vietnamese_meaning(pos_meaning, html_text, fallback_word)

    if not clean:
        clean = clean_vietnamese_meaning(desc, html_text, fallback_word)

    # Nếu sau khi làm sạch, nghĩa vẫn là chuỗi fallback_word hoặc chứa tham chiếu chéo không rõ ràng,
    # tra cứu liên kết tham chiếu trong cơ sở dữ liệu SQLite (chặn vòng lặp và giới hạn độ sâu <= 2)
    curr_key = (current_word or fallback_word or "").strip().lower()
    visited = (_visited | {curr_key}) if _visited is not None else ({curr_key} if curr_key else set())

    conn = get_db_connection()
    if _depth < 2 and conn and (clean == fallback_word or clean.startswith('xem ') or clean.startswith('như ') or not VN_CHAR_REGEX.search(clean)):
        target_ref = _resolve_reference_target(desc, html_text, current_word or fallback_word)
        if target_ref and target_ref not in visited:
            try:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT word, pronounce, description, html FROM av WHERE word = ? COLLATE NOCASE ORDER BY length(html) DESC LIMIT 1",
                    (target_ref,)
                )
                row = cursor.fetchone()
                if row:
                    ref_pos, ref_clean = _clean_definition(
                        row[2],
                        row[3],
                        target_ref,
                        target_ref,
                        target_pos=target_pos,
                        _visited=visited | {target_ref},
                        _depth=_depth + 1,
                    )
                    if ref_clean and ref_clean != target_ref:
                        if pos == "vocabulary" and ref_pos != "vocabulary":
                            pos = ref_pos
                        clean = f"{ref_clean} (dạng của {target_ref})"
            except Exception as e:
                logger.debug(f"Failed to resolve reference for {target_ref}: {e}")

    return pos, clean or fallback_word

def _parse_row(word: str, pronounce: Optional[str], desc: Optional[str], html_text: Optional[str], query_word: str = "", target_pos: Optional[str] = None) -> Dict[str, Any]:
    """Chuẩn hóa dữ liệu thô từ SQLite thành cấu trúc từ vựng chuẩn."""
    clean_ipa = f"/{pronounce.strip()}/" if pronounce and pronounce.strip() else f"/{word}/"
    pos, meaning = _clean_definition(desc, html_text, word, current_word=query_word or word, target_pos=target_pos)

    example_sentence = ""
    example_vi = ""
    if html_text:
        matches = re.findall(r'<li>\s*([a-zA-Z0-9\s,\'\"\-\?]+):\s*<i>\s*([^<]+)</i>', html_text)
        for cand_sent, cand_vi in matches:
            cand_sent = re.sub(r'</?[a-zA-Z][^>]*>', '', cand_sent).strip()
            cand_vi = re.sub(r'</?[a-zA-Z][^>]*>', '', cand_vi).strip()
            if len(cand_sent) >= 5 and re.search(r'[a-zA-Z]', cand_sent):
                example_sentence = cand_sent
                example_vi = cand_vi
                break

    return {
        "word": word,
        "ipa": clean_ipa,
        "pos": pos,
        "meaning_vi": meaning,
        "example_sentence": example_sentence,
        "example_vi": example_vi,
        "html": html_text or "",
        "source": "offline_dict_108k"
    }

def generate_lemmatized_candidates(clean_word: str) -> List[str]:
    """
    Thuật toán sinh danh sách từ ứng viên theo thứ tự ưu tiên (Lemmatization Pipeline):
    1. Kiểm tra trực tiếp dạng gốc.
    2. Bỏ tiền tố thông dụng: to, the, a, an.
    3. Bỏ dấu câu xung quanh (quotes, commas, dots, brackets...).
    4. Xử lý từ ghép có gạch nối (cutting-edge -> cutting edge, cuttingedge, cutting, edge).
    5. Động từ bất quy tắc, số nhiều bất quy tắc, so sánh hơn/nhất bất quy tắc.
    6. Trạng từ hóa (-ly, -ily, -ally, -bly).
    7. So sánh hơn & nhất (-er, -est, -ier, -iest).
    8. Danh từ hóa (-ness, -ment, -ation, -ition, -tion, -sion, -ity, -ance, -ence).
    9. Biến thể chia động từ & danh từ số nhiều (-ies, -ves, -es, -s, -ing, -ed) kèm rút gọn phụ âm đôi.
    """
    clean_word = (clean_word or "").strip().lower()
    if not clean_word:
        return []

    ordered_cands: List[str] = []
    seen: Set[str] = set()

    def add_cand(w: str):
        cw = w.strip().lower()
        if cw and cw not in seen and len(cw) >= 1:
            seen.add(cw)
            ordered_cands.append(cw)

    # 1. Từ gốc
    add_cand(clean_word)

    # 2. Bỏ tiền tố to, the, a, an
    base_no_prefix = re.sub(r'^(?:to\s+|the\s+|a\s+|an\s+)', '', clean_word).strip()
    if base_no_prefix:
        add_cand(base_no_prefix)

    # 3. Bỏ dấu câu và ký tự đặc biệt ở rìa
    stripped = re.sub(r"^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$", "", base_no_prefix or clean_word)
    if stripped:
        add_cand(stripped)

    # 4. Từ ghép có dấu gạch nối (Hyphenated words)
    target_for_hyphen = stripped or clean_word
    if "-" in target_for_hyphen:
        # Dạng thay gạch nối bằng khoảng trắng: cutting-edge -> cutting edge
        add_cand(target_for_hyphen.replace("-", " "))
        # Dạng dính liền: cutting-edge -> cuttingedge
        add_cand(target_for_hyphen.replace("-", ""))

    # 5. Động từ, danh từ, so sánh bất quy tắc
    for c in list(ordered_cands):
        if c in IRREGULAR_LEMMAS:
            add_cand(IRREGULAR_LEMMAS[c])

    # 6. Biến thể hình thái học (Morphological Rule-based Transformations)
    for c in list(ordered_cands):
        # 6.1. Trạng từ (Adverbs)
        if c.endswith("ily") and len(c) > 4:
            add_cand(c[:-3] + "y")      # happily -> happy, easily -> easy
        elif c.endswith("ally") and len(c) > 5:
            add_cand(c[:-4] + "ic")     # automatically -> automatic, basically -> basic
            add_cand(c[:-2])            # critically -> critical
        elif c.endswith("bly") and len(c) > 4:
            add_cand(c[:-1] + "e")      # comfortably -> comfortable, responsibly -> responsible
        elif c.endswith("ly") and len(c) > 3:
            add_cand(c[:-2])            # smoothly -> smooth, seamlessly -> seamless, meticulously -> meticulous

        # 6.2. So sánh hơn & nhất (Comparatives & Superlatives)
        if c.endswith("iest") and len(c) > 5:
            add_cand(c[:-4] + "y")      # happiest -> happy, easiest -> easy
        elif c.endswith("ier") and len(c) > 4:
            add_cand(c[:-3] + "y")      # happier -> happy, easier -> easy
        elif c.endswith("est") and len(c) > 4:
            add_cand(c[:-3])            # fastest -> fast
            add_cand(c[:-2])            # largest -> large
            # Giảm phụ âm đôi: biggest -> big, hottest -> hot
            if len(c) > 5 and c[-4] == c[-5]:
                add_cand(c[:-4])
        elif c.endswith("er") and len(c) > 3:
            add_cand(c[:-2])            # faster -> fast
            add_cand(c[:-1])            # larger -> large
            # Giảm phụ âm đôi: bigger -> big, thinner -> thin
            if len(c) > 4 and c[-3] == c[-4]:
                add_cand(c[:-3])

        # 6.3. Danh từ hóa (Nominalizations)
        if c.endswith("ness") and len(c) > 5:
            add_cand(c[:-4])            # darkness -> dark
            if c[:-4].endswith("i"):
                add_cand(c[:-5] + "y")  # happiness -> happy, loneliness -> lonely
        elif c.endswith("ment") and len(c) > 5:
            add_cand(c[:-4])            # development -> develop, management -> manage
            add_cand(c[:-4] + "e")      # achievement -> achieve
        elif c.endswith("ation") and len(c) > 6:
            add_cand(c[:-5] + "e")      # creation -> create, organization -> organize
            add_cand(c[:-5])            # consideration -> consider, information -> inform
        elif c.endswith("ition") and len(c) > 6:
            add_cand(c[:-5] + "e")      # definition -> define, competition -> compete
        elif c.endswith("tion") and len(c) > 5:
            add_cand(c[:-4] + "t")      # protection -> protect, action -> act
            add_cand(c[:-4] + "te")
            add_cand(c[:-4])
        elif c.endswith("sion") and len(c) > 5:
            add_cand(c[:-4] + "de")     # decision -> decide, conclusion -> conclude
            add_cand(c[:-4] + "se")
            add_cand(c[:-4])            # discussion -> discuss
        elif c.endswith("ity") and len(c) > 4:
            add_cand(c[:-3] + "e")      # activity -> active, creativity -> creative
            add_cand(c[:-3])            # ability -> able
        elif c.endswith("ance") and len(c) > 5:
            add_cand(c[:-4] + "e")      # performance -> perform, guidance -> guide
            add_cand(c[:-4])
        elif c.endswith("ence") and len(c) > 5:
            add_cand(c[:-4] + "e")      # difference -> differ, presence -> present
            add_cand(c[:-4])

        # 6.4. Động từ và Danh từ số nhiều chuẩn (Regular Inflections)
        if c.endswith("ies") and len(c) > 4:
            add_cand(c[:-3] + "y")      # studies -> study, categories -> category
        elif c.endswith("ves") and len(c) > 4:
            add_cand(c[:-1])            # moves -> move, curves -> curve, solves -> solve
            add_cand(c[:-3] + "f")      # leaves -> leaf, knives -> knife
            add_cand(c[:-3] + "fe")     # lives -> life
        elif c.endswith("es") and len(c) > 3:
            add_cand(c[:-2])            # boxes -> box, watches -> watch
            add_cand(c[:-1])            # values -> value
        elif c.endswith("s") and len(c) > 3 and not c.endswith("ss"):
            add_cand(c[:-1])            # words -> word, runs -> run

        # V-ing
        if c.endswith("ing") and len(c) > 4:
            add_cand(c[:-3])            # talking -> talk, studying -> study
            # lying -> lie, dying -> die, tying -> tie (ưu tiên trước -ing -> -e như lye/dye)
            if c.endswith("ying"):
                add_cand(c[:-4] + "ie")
            add_cand(c[:-3] + "e")      # making -> make, hoping -> hope
            # Giảm phụ âm đôi: running -> run, swimming -> swim, stopping -> stop
            if len(c) > 5 and c[-4] == c[-5]:
                add_cand(c[:-4])

        # V-ed
        if c.endswith("ed") and len(c) > 3:
            add_cand(c[:-2])            # walked -> walk
            add_cand(c[:-1])            # loved -> love
            if c.endswith("ied") and len(c) > 4:
                add_cand(c[:-3] + "y")  # studied -> study, carried -> carry
            # Giảm phụ âm đôi: stopped -> stop, planned -> plan
            if len(c) > 4 and c[-3] == c[-4]:
                add_cand(c[:-3])

    return ordered_cands

# LRU Cache trong bộ nhớ RAM cho 8192 từ tra cứu thường xuyên nhất
@lru_cache(maxsize=8192)
def _cached_lookup(clean_word: str) -> Optional[Tuple[str, str, str, str, str]]:
    """Tra cứu cache và SQLite B-Tree, trả về tuple dữ liệu thô."""
    conn = get_db_connection()
    if not conn:
        return None

    clean_lower = clean_word.lower()

    # Bỏ qua các từ chỉ có 1 chữ cái đơn lẻ ngoài 'a' và 'i' (tránh trả nghĩa chữ số La Mã cho 'c', 'v', 'x', v.v.)
    if len(clean_lower) == 1 and clean_lower not in ('a', 'i'):
        return None

    # 1. Kiểm tra danh mục ghi đè ưu tiên cao nhất (Common Words Overrides)
    if clean_lower in COMMON_WORD_OVERRIDES:
        cdata = COMMON_WORD_OVERRIDES[clean_lower]
        return (
            cdata.get('word', clean_lower),
            cdata['ipa'].strip('/'),
            f"{cdata['pos']}: {cdata['meaning_vi']}",
            f"<h1>{clean_lower}</h1><h3><i>{cdata['ipa']}</i></h3><h2>{cdata['pos']}</h2><ul><li>{cdata['meaning_vi']}</li></ul>",
            clean_lower
        )

    # 2. Kiểm tra danh mục dạng chia động từ/tính từ chuẩn xác (Inflected Forms Map)
    if clean_lower in INFLECTED_FORMS_MAP:
        idata = INFLECTED_FORMS_MAP[clean_lower]
        return (
            idata.get('word', clean_lower),
            idata['ipa'].strip('/'),
            f"{idata['pos']}: {idata['meaning_vi']}",
            f"<h1>{clean_lower}</h1><h3><i>{idata['ipa']}</i></h3><h2>{idata['pos']}</h2><ul><li>{idata['meaning_vi']}</li></ul>",
            clean_lower
        )

    # 3. Ưu tiên kiểm tra từ điển từ ghép định nghĩa sẵn (Compound words)
    if clean_lower in COMPOUND_WORDS_MAP:
        cdata = COMPOUND_WORDS_MAP[clean_lower]
        return (
            cdata['word'], 
            cdata['ipa'].strip('/'), 
            f"{cdata['pos']}: {cdata['meaning_vi']}", 
            f"<h1>{cdata['word']}</h1><h3><i>{cdata['ipa']}</i></h3><h2>{cdata['pos']}</h2><ul><li>{cdata['meaning_vi']}</li></ul>", 
            clean_lower
        )

    candidates = generate_lemmatized_candidates(clean_word)
    if not candidates:
        return None

    cursor = conn.cursor()
    placeholders = ",".join("?" for _ in candidates)
    cursor.execute(
        f"SELECT word, pronounce, description, html FROM av WHERE word COLLATE NOCASE IN ({placeholders}) ORDER BY length(html) DESC",
        candidates,
    )
    best_by_word: Dict[str, Tuple[str, str, str, str]] = {}
    for row in cursor.fetchall():
        clean_row_word = (row[0] or "").lstrip("\ufeff").strip()
        key = clean_row_word.lower()
        if not key or key in best_by_word:
            continue
        best_by_word[key] = (clean_row_word, row[1] or "", row[2] or "", row[3] or "")

    fallback_row = None
    for cand in candidates:
        matched = best_by_word.get(cand)
        if not matched:
            continue
        desc = matched[2]
        part = desc.split(":", 1)[1] if ":" in desc else desc
        candidate_tuple = (matched[0], matched[1], desc, matched[3], cand)
        if VN_CHAR_REGEX.search(part):
            return candidate_tuple
        if fallback_row is None:
            fallback_row = candidate_tuple

    return fallback_row


def _apply_inflection_adjustment(item: Dict[str, Any], orig_lower: str, matched_cand: str) -> None:
    """Tinh chỉnh POS và nghĩa cho biến thể phái sinh, dùng chung giữa tra cứu đơn và hàng loạt."""
    if matched_cand == orig_lower:
        return
    if orig_lower.endswith("ly") and item["pos"] != "adverb":
        item["pos"] = "adverb"
        if not item["meaning_vi"].startswith("một cách ") and not item["meaning_vi"].startswith("theo cách "):
            item["meaning_vi"] = f"một cách {item['meaning_vi']} (từ {matched_cand})"
    elif (orig_lower.endswith("er") or orig_lower.endswith("est")) and item["pos"] == "adjective":
        degree = "nhất" if orig_lower.endswith("est") else "hơn"
        item["pos"] = "adjective"
        item["meaning_vi"] = f"{item['meaning_vi']} {degree} (từ {matched_cand})"
    elif orig_lower.endswith("ed") and len(orig_lower) > 3:
        item["pos"] = "verb"
        if item.get("html"):
            verb_meaning = _extract_pos_meaning_from_html(item["html"], "verb")
            if verb_meaning:
                item["meaning_vi"] = clean_vietnamese_meaning(verb_meaning, item["html"], orig_lower)
    elif orig_lower.endswith("ing") and len(orig_lower) > 4:
        item["pos"] = "verb"
        if item.get("html"):
            verb_meaning = _extract_pos_meaning_from_html(item["html"], "verb")
            if verb_meaning:
                item["meaning_vi"] = clean_vietnamese_meaning(verb_meaning, item["html"], orig_lower)

def lookup_full_dict(word: str, target_pos: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Tra cứu siêu tốc từ điển 108.000 từ kết hợp Lemmatization toàn diện.
    Thời gian phản hồi: ~0.005ms (trong RAM) / ~0.03ms (SQLite B-Tree).
    Tự động chuẩn hóa:
    - Loại bỏ đầu vào không chứa chữ cái ASCII hoặc chứa ký tự đặc biệt không hợp lệ (C++, 1234, -, ').
    - Ưu tiên cao nhất các từ thông dụng (COMMON_WORD_OVERRIDES) và biến thể chia thì chuẩn xác (INFLECTED_FORMS_MAP).
    - Xử lý từ ghép có gạch nối (cutting-edge, well-known)
    - Động từ bất quy tắc (went -> go, saw -> see, bought -> buy)
    - Trạng từ (-ly, -ily, -ally, -bly)
    - So sánh hơn/nhất (-er, -est, -ier, -iest)
    - Danh từ hóa (-ness, -ment, -ation)
    - Rút gọn phụ âm đôi (running -> run, stopped -> stop)
    """
    if not word:
        return None
    clean = (word or "").strip().lower()
    if not clean:
        return None

    # Lọc bỏ đầu vào rác: không có chữ cái ASCII hoặc chứa chuỗi ký tự đặc biệt không hợp lệ (như C++, 1234, -, ')
    if not re.search(r'[a-zA-Z]', clean) or re.search(r'[^a-zA-Z\s\-\']', clean) or clean.strip(" -'") == "":
        return None

    # Bỏ qua các từ chỉ có 1 chữ cái đơn lẻ ngoài 'a' và 'i' (tránh trả nghĩa chữ số La Mã cho 'c', 'v', 'x', v.v.)
    if len(clean) == 1 and clean not in ('a', 'i'):
        return None

    # 1. Kiểm tra danh mục ghi đè ưu tiên từ vựng phổ biến (COMMON_WORD_OVERRIDES)
    if clean in COMMON_WORD_OVERRIDES:
        cdata = COMMON_WORD_OVERRIDES[clean]
        return {
            "word": cdata.get('word', clean),
            "ipa": cdata['ipa'],
            "pos": cdata['pos'],
            "meaning_vi": cdata['meaning_vi'],
            "example_sentence": cdata.get('example_sentence', ''),
            "example_vi": cdata.get('example_vi', ''),
            "html": f"<h1>{clean}</h1><h3><i>{cdata['ipa']}</i></h3><h2>{cdata['pos']}</h2><ul><li>{cdata['meaning_vi']}</li></ul>",
            "source": "offline_dict_108k",
            "query_word": clean
        }

    # 2. Kiểm tra danh mục chia thì/hình thái chuẩn xác (INFLECTED_FORMS_MAP)
    if clean in INFLECTED_FORMS_MAP:
        idata = INFLECTED_FORMS_MAP[clean]
        return {
            "word": idata.get('word', clean),
            "ipa": idata['ipa'],
            "pos": idata['pos'],
            "meaning_vi": idata['meaning_vi'],
            "example_sentence": idata.get('example_sentence', ''),
            "example_vi": idata.get('example_vi', ''),
            "html": f"<h1>{clean}</h1><h3><i>{idata['ipa']}</i></h3><h2>{idata['pos']}</h2><ul><li>{idata['meaning_vi']}</li></ul>",
            "source": "offline_dict_108k",
            "query_word": clean
        }

    # 3. Kiểm tra map từ ghép đặc biệt
    if clean in COMPOUND_WORDS_MAP:
        cdata = COMPOUND_WORDS_MAP[clean]
        return {
            "word": cdata['word'],
            "ipa": cdata['ipa'],
            "pos": cdata['pos'],
            "meaning_vi": cdata['meaning_vi'],
            "example_sentence": cdata.get('example_sentence', ''),
            "example_vi": cdata.get('example_vi', ''),
            "html": f"<h1>{cdata['word']}</h1><h3><i>{cdata['ipa']}</i></h3><h2>{cdata['pos']}</h2><ul><li>{cdata['meaning_vi']}</li></ul>",
            "source": "offline_dict_108k",
            "query_word": clean
        }

    raw_tuple = _cached_lookup(clean)
    if not raw_tuple:
        return None

    w, pron, desc, html_text, matched_cand = raw_tuple
    res = _parse_row(w, pron, desc, html_text, query_word=clean, target_pos=target_pos)
    res["query_word"] = clean
    res["matched_candidate"] = matched_cand

    # Nếu từ gốc tra cứu là một biến thể phái sinh (ví dụ faster -> fast, seamlessly -> seamless, walked -> walk),
    # bổ sung và chỉnh sửa ngữ nghĩa và POS chuẩn xác theo ngữ cảnh biến thể
    _apply_inflection_adjustment(res, clean, matched_cand)

    return res

def lookup_full_dict_bulk(words: List[str], target_pos: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """
    Tra cứu hàng loạt nhiều từ cùng lúc (O(1) B-Tree Index).
    Thời gian phản hồi: ~0.2ms cho 50-100 từ.
    Áp dụng toàn bộ hệ thống Lemmatization: động từ bất quy tắc, trạng từ,
    so sánh hơn/nhất, danh từ hóa, từ ghép có gạch nối và rút gọn phụ âm đôi.
    """
    results: Dict[str, Dict[str, Any]] = {}
    if not words:
        return results

    conn = get_db_connection()
    if not conn:
        return results

    # Ánh xạ từ cần tìm sang danh sách ứng viên (candidate mapping)
    word_to_cands: Dict[str, List[str]] = {}
    all_query_cands: Set[str] = set()

    for w in words:
        wl = (w or "").strip().lower()
        if not wl:
            continue

        # Lọc bỏ đầu vào rác không hợp lệ
        if not re.search(r'[a-zA-Z]', wl) or re.search(r'[^a-zA-Z\s\-\']', wl) or wl.strip(" -'") == "":
            continue

        # Bỏ qua các từ chỉ có 1 chữ cái đơn lẻ ngoài 'a' và 'i'
        if len(wl) == 1 and wl not in ('a', 'i'):
            continue

        # 1. Kiểm tra trước trong COMMON_WORD_OVERRIDES
        if wl in COMMON_WORD_OVERRIDES:
            cdata = COMMON_WORD_OVERRIDES[wl]
            results[w] = {
                "word": cdata.get('word', wl),
                "ipa": cdata['ipa'],
                "pos": cdata['pos'],
                "meaning_vi": cdata['meaning_vi'],
                "example_sentence": cdata.get('example_sentence', ''),
                "example_vi": cdata.get('example_vi', ''),
                "html": f"<h1>{wl}</h1><h3><i>{cdata['ipa']}</i></h3><h2>{cdata['pos']}</h2><ul><li>{cdata['meaning_vi']}</li></ul>",
                "source": "offline_dict_108k",
                "query_word": wl
            }
            continue

        # 2. Kiểm tra trước trong INFLECTED_FORMS_MAP
        if wl in INFLECTED_FORMS_MAP:
            idata = INFLECTED_FORMS_MAP[wl]
            results[w] = {
                "word": idata.get('word', wl),
                "ipa": idata['ipa'],
                "pos": idata['pos'],
                "meaning_vi": idata['meaning_vi'],
                "example_sentence": idata.get('example_sentence', ''),
                "example_vi": idata.get('example_vi', ''),
                "html": f"<h1>{wl}</h1><h3><i>{idata['ipa']}</i></h3><h2>{idata['pos']}</h2><ul><li>{idata['meaning_vi']}</li></ul>",
                "source": "offline_dict_108k",
                "query_word": wl
            }
            continue

        # 3. Kiểm tra trước trong COMPOUND_WORDS_MAP
        if wl in COMPOUND_WORDS_MAP:
            cdata = COMPOUND_WORDS_MAP[wl]
            results[w] = {
                "word": cdata['word'],
                "ipa": cdata['ipa'],
                "pos": cdata['pos'],
                "meaning_vi": cdata['meaning_vi'],
                "example_sentence": cdata.get('example_sentence', ''),
                "example_vi": cdata.get('example_vi', ''),
                "html": f"<h1>{cdata['word']}</h1><h3><i>{cdata['ipa']}</i></h3><h2>{cdata['pos']}</h2><ul><li>{cdata['meaning_vi']}</li></ul>",
                "source": "offline_dict_108k",
                "query_word": wl
            }
            continue

        cands = generate_lemmatized_candidates(wl)
        word_to_cands[w] = cands
        all_query_cands.update(cands)

    if not all_query_cands:
        return results

    cand_list = list(all_query_cands)
    found_db: Dict[str, Dict[str, Any]] = {}

    cursor = conn.cursor()
    chunk_size = 150
    for i in range(0, len(cand_list), chunk_size):
        chunk = cand_list[i:i + chunk_size]
        placeholders = ",".join("?" for _ in chunk)
        cursor.execute(
            f"SELECT word, pronounce, description, html FROM av WHERE word COLLATE NOCASE IN ({placeholders}) ORDER BY length(html) DESC",
            chunk
        )
        for row in cursor.fetchall():
            clean_row_word = (row[0] or "").lstrip("\ufeff").strip()
            row_word = clean_row_word.lower()
            if row_word and row_word not in found_db:
                found_db[row_word] = _parse_row(clean_row_word, row[1], row[2], row[3], query_word=row_word, target_pos=target_pos)

    # Ghép kết quả cho từng từ đầu vào ban đầu theo đúng thứ tự ưu tiên của ứng viên (ưu tiên bản có nghĩa tiếng Việt)
    for original_w, cands in word_to_cands.items():
        if original_w in results:
            continue
        chosen_c = None
        for c in cands:
            if c in found_db:
                if chosen_c is None:
                    chosen_c = c
                if VN_CHAR_REGEX.search(found_db[c].get("meaning_vi", "")):
                    chosen_c = c
                    break
        if chosen_c is not None:
            c = chosen_c
            item = dict(found_db[c])
            item["query_word"] = original_w
            item["matched_candidate"] = c

            # Tinh chỉnh nghĩa cho biến thể phái sinh nếu cần
            orig_lower = original_w.strip().lower()
            _apply_inflection_adjustment(item, orig_lower, c)

            results[original_w] = item

    return results

TOPIC_DOMAIN_MAP: Dict[str, Tuple[List[str], List[str], List[str]]] = {
    "economy": (["kinh tế", "tài chính"], ["economy", "finance"], ["econ", "kinh tế", "tài chính"]),
    "finance": (["tài chính", "kinh tế"], ["finance", "economy"], ["econ", "tài chính", "kinh tế"]),
    "kinh tế": (["kinh tế", "tài chính"], ["economy", "finance"], ["econ", "kinh tế", "tài chính"]),
    "tài chính": (["tài chính", "kinh tế"], ["finance", "economy"], ["econ", "tài chính", "kinh tế"]),
    "technology": (["công nghệ", "kỹ thuật", "tin học"], ["technology", "computing"], ["tech", "công nghệ", "tin học", "kỹ thuật"]),
    "tech": (["công nghệ", "kỹ thuật", "tin học"], ["technology", "computing"], ["tech", "công nghệ", "tin học"]),
    "công nghệ": (["công nghệ", "kỹ thuật", "tin học"], ["technology", "computing"], ["tech", "công nghệ", "tin học", "kỹ thuật"]),
    "tin học": (["tin học", "công nghệ"], ["computing", "software"], ["tech", "tin học"]),
    "medicine": (["y học", "sức khỏe", "giải phẫu"], ["medicine", "health"], ["y học", "giải phẫu"]),
    "health": (["sức khỏe", "y học"], ["health", "medicine"], ["y học", "sức khỏe"]),
    "y học": (["y học", "giải phẫu", "sức khỏe"], ["medicine", "medical"], ["y học", "giải phẫu"]),
    "sức khỏe": (["sức khỏe", "y học"], ["health", "medicine"], ["y học", "sức khỏe"]),
    "environment": (["môi trường", "sinh thái"], ["environment", "ecology"], ["môi trường", "sinh vật học"]),
    "môi trường": (["môi trường", "sinh thái"], ["environment", "ecology"], ["môi trường", "sinh vật học"]),
    "travel": (["du lịch", "hàng hải"], ["travel", "tourism"], ["du lịch", "hàng hải"]),
    "du lịch": (["du lịch", "khách sạn"], ["travel", "tourism"], ["du lịch"]),
    "education": (["giáo dục", "học tập"], ["education", "academic"], ["giáo dục"]),
    "giáo dục": (["giáo dục", "học tập"], ["education", "school"], ["giáo dục"]),
    "sport": (["thể thao"], ["sport", "athletics"], ["thể thao"]),
    "sports": (["thể thao"], ["sports", "athletics"], ["thể thao"]),
    "thể thao": (["thể thao"], ["sports", "athletics"], ["thể thao"]),
    "music": (["âm nhạc"], ["music", "musical"], ["âm nhạc"]),
    "âm nhạc": (["âm nhạc"], ["music", "musical"], ["âm nhạc"]),
    "law": (["pháp lý", "luật"], ["law", "legal"], ["pháp lý"]),
    "legal": (["pháp lý", "luật"], ["legal", "law"], ["pháp lý"]),
    "pháp lý": (["pháp lý", "luật"], ["law", "legal"], ["pháp lý"]),
    "food": (["ẩm thực", "nấu ăn", "thức ăn"], ["food", "cooking"], ["ẩm thực", "nấu ăn"]),
    "cooking": (["nấu ăn", "ẩm thực"], ["cooking", "cuisine"], ["nấu ăn", "ẩm thực"]),
    "nấu ăn": (["nấu ăn", "ẩm thực"], ["cooking", "cuisine"], ["nấu ăn", "ẩm thực"]),
    "ẩm thực": (["ẩm thực", "nấu ăn"], ["cuisine", "food"], ["ẩm thực", "nấu ăn"]),
    "science": (["khoa học", "vật lý", "hoá học"], ["science", "research"], ["khoa học", "vật lý", "hoá học"]),
    "khoa học": (["khoa học", "nghiên cứu"], ["science", "research"], ["khoa học"]),
    "business": (["kinh doanh", "thương mại"], ["business", "commerce"], ["econ", "kinh doanh", "thương mại"]),
    "kinh doanh": (["kinh doanh", "thương mại"], ["business", "commerce"], ["econ", "kinh doanh"]),
    "psychology": (["tâm lý"], ["psychology", "mental"], ["tâm lý"]),
    "tâm lý": (["tâm lý"], ["psychology", "mental"], ["tâm lý"]),
    "architecture": (["kiến trúc", "xây dựng"], ["architecture", "building"], ["kiến trúc"]),
    "kiến trúc": (["kiến trúc", "xây dựng"], ["architecture", "building"], ["kiến trúc"]),
    "biology": (["sinh vật học", "sinh học"], ["biology", "organism"], ["sinh vật học", "sinh học"]),
    "sinh học": (["sinh học", "sinh vật học"], ["biology", "organism"], ["sinh vật học", "sinh học"]),
    "chemistry": (["hoá học", "hóa học"], ["chemistry", "chemical"], ["hoá học"]),
    "hóa học": (["hoá học", "hóa học"], ["chemistry", "chemical"], ["hoá học"]),
    "physics": (["vật lý"], ["physics", "physical"], ["vật lý"]),
    "vật lý": (["vật lý"], ["physics", "physical"], ["vật lý"]),
    "military": (["quân sự"], ["military", "army"], ["quân sự"]),
    "quân sự": (["quân sự"], ["military", "army"], ["quân sự"]),
    "job": (["việc làm", "nghề nghiệp", "phỏng vấn"], ["job", "career", "interview"], ["việc làm", "nghề nghiệp"]),
    "interview": (["phỏng vấn", "tuyển dụng", "việc làm"], ["interview", "recruitment", "job"], ["phỏng vấn", "việc làm"]),
    "career": (["nghề nghiệp", "việc làm"], ["career", "employment"], ["nghề nghiệp", "việc làm"]),
    "việc làm": (["việc làm", "nghề nghiệp"], ["job", "employment"], ["việc làm", "nghề nghiệp"]),
    "phỏng vấn": (["phỏng vấn", "tuyển dụng"], ["interview", "recruitment"], ["phỏng vấn"]),
}


def ensure_fts_index(conn: Optional[sqlite3.Connection] = None) -> bool:
    """Kiểm tra trạng thái bảng FTS5 `av_fts` so với bảng `av` khi khởi động (chỉ cảnh báo, không rebuild)."""
    own_conn = conn is None
    if own_conn:
        if not os.path.exists(DICT_DB_PATH):
            return False
        conn = sqlite3.connect(f"file:{DICT_DB_PATH}?mode=ro", uri=True, timeout=10.0)
    try:
        fts_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='av_fts'"
        ).fetchone()
        if not fts_exists:
            logger.warning("FTS5 table 'av_fts' is missing; run import_wiktionary_100k.py to rebuild.")
            return False
        av_cnt = conn.execute("SELECT COUNT(*) FROM av").fetchone()[0]
        fts_cnt = conn.execute("SELECT COUNT(*) FROM av_fts_docsize").fetchone()[0]
        if fts_cnt != av_cnt:
            logger.warning(
                f"FTS5 index 'av_fts' row count mismatch (av_fts={fts_cnt}, av={av_cnt}); "
                "run import_wiktionary_100k.py to rebuild."
            )
            return False
        return True
    except Exception as e:
        logger.warning(f"ensure_fts_index check failed: {e}")
        return False
    finally:
        if own_conn:
            conn.close()


def lookup_va_to_en(vi_query: str) -> List[str]:
    """Tra cứu nhanh bảng Việt-Anh (`va`) để đổi chủ đề tiếng Việt sang từ khóa tiếng Anh."""
    conn = get_db_connection()
    if not conn:
        return []
    q = " ".join((vi_query or "").strip().lower().split())
    if not q:
        return []
    out: List[str] = []
    seen = set()
    try:
        rows = conn.execute(
            "SELECT description FROM va WHERE word = ? COLLATE NOCASE LIMIT 3",
            (q,),
        ).fetchall()
        for (desc,) in rows:
            if not desc:
                continue
            body = desc.split(":", 1)[1] if ":" in desc else desc
            for part in re.split(r"[;,/]+", body):
                cand = re.sub(r"\([^)]*\)", "", part).strip()
                cand = re.sub(r"^(?:to\s+|the\s+|a\s+|an\s+)", "", cand, flags=re.IGNORECASE).strip()
                if 2 <= len(cand) <= 32 and re.match(r"^[a-zA-Z][a-zA-Z\s\-]+$", cand):
                    cl = cand.lower()
                    if cl not in seen and lookup_full_dict(cl) is not None:
                        seen.add(cl)
                        out.append(cl)
                        if len(out) >= 4:
                            return out
    except Exception as e:
        logger.debug(f"lookup_va_to_en failed for {q!r}: {e}")
    return out


def search_av_fts_by_terms(terms: List[str], limit: int = 120) -> List[Dict[str, Any]]:
    """Tìm kiếm toàn văn FTS5 an toàn trên bảng `av` theo danh sách từ khóa Anh/Việt."""
    conn = get_db_connection()
    if not conn or not terms:
        return []

    clauses: List[str] = []
    seen_c = set()
    for raw_t in terms:
        toks = re.findall(r"[^\W_]+", str(raw_t or "").strip(), flags=re.UNICODE)
        toks = [t for t in toks if len(t) >= 2]
        if not toks:
            continue
        phrase = " ".join(toks[:4])
        if phrase.lower() not in seen_c:
            seen_c.add(phrase.lower())
            clauses.append(f'"{phrase}"')
        if len(clauses) >= 12:
            break

    if not clauses:
        return []

    fts_query = " OR ".join(clauses)
    results: List[Dict[str, Any]] = []
    seen_w = set()
    try:
        rows = conn.execute(
            "SELECT a.word, a.pronounce, a.description, a.html "
            "FROM av_fts f JOIN av a ON a.id = f.rowid "
            "WHERE av_fts MATCH ? ORDER BY bm25(av_fts) LIMIT ?",
            (fts_query, max(1, min(int(limit), 300))),
        ).fetchall()
        for word, pron, desc, html_text in rows:
            w = (word or "").lstrip("\ufeff").strip()
            wl = w.lower()
            if (
                not w
                or len(w) < 2
                or len(w.split()) > 3
                or not re.match(r"^[a-zA-Z][a-zA-Z\s\-']+$", w)
                or wl in seen_w
            ):
                continue
            seen_w.add(wl)
            parsed = _parse_row(w, pron, desc, html_text, query_word=wl)
            parsed["_raw_desc"] = desc or ""
            parsed["_from_fts"] = True
            results.append(parsed)
    except sqlite3.OperationalError as e:
        logger.debug(f"FTS5 search error for {fts_query!r}: {e}")
    except Exception as e:
        logger.warning(f"search_av_fts_by_terms failed: {e}")
    return results


__all__ = [
    "get_db_connection",
    "clean_vietnamese_meaning",
    "generate_lemmatized_candidates",
    "lookup_full_dict",
    "lookup_full_dict_bulk",
    "ensure_fts_index",
    "lookup_va_to_en",
    "search_av_fts_by_terms",
    "TOPIC_DOMAIN_MAP",
    "COMMON_WORD_OVERRIDES",
    "INFLECTED_FORMS_MAP",
    "COMPOUND_WORDS_MAP",
    "IRREGULAR_LEMMAS",
]
