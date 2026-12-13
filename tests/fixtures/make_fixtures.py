"""Generate deterministic general-purpose vocabulary import fixtures."""
import csv
import os
import docx

FIXTURES_DIR = os.path.dirname(os.path.abspath(__file__))


def make_sample_table_docx(path: str) -> None:
    doc = docx.Document()
    doc.add_heading("Vocabulary Table Fixture", level=1)
    headers = ["Từ vựng", "Loại từ", "Phiên âm", "Nghĩa", "Đồng nghĩa", "Trái nghĩa", "Unit"]
    rows = [
        ["innovative", "adj", "/ˈɪn.ə.veɪ.tɪv/", "đổi mới, sáng tạo", "creative, inventive, original", "traditional, conventional", "Unit 6"],
        ["sustainable", "adj", "/səˈsteɪ.nə.bəl/", "bền vững", "viable, renewable, eco-friendly", "unsustainable, temporary", "Unit 6"],
        ["break the ice", "idiom", "/breɪk ði aɪs/", "phá vỡ sự ngượng ngùng", "ease tension, warm up", "create awkwardness, stiffen", "Unit 6"],
        ["mitigate", "v", "/ˈmɪt.ɪ.ɡeɪt/", "giảm nhẹ, làm dịu", "alleviate, reduce, ease", "aggravate, worsen", "Unit 6"],
        ["resilience", "n", "/rɪˈzɪl.jəns/", "khả năng phục hồi", "toughness, adaptability, grit", "fragility, vulnerability", "Unit 6"],
        ["ubiquitous", "adj", "/juːˈbɪk.wɪ.təs/", "phổ biến khắp nơi", "omnipresent, pervasive, widespread", "rare, scarce", "Unit 6"],
        ["pragmatic", "adj", "/præɡˈmæt.ɪk/", "thực tế, thực dụng", "practical, realistic, sensible", "idealistic, impractical", "Unit 7"],
        ["burn the midnight oil", "idiom", "/bɜːn ðə ˈmɪd.naɪt ɔɪl/", "thức khuya làm việc", "work late, stay up studying", "clock off early, slack off", "Unit 7"],
        ["lucrative", "adj", "/ˈluː.krə.tɪv/", "sinh lời cao", "profitable, remunerative, rewarding", "unprofitable, loss-making", "Unit 7"],
        ["obsolete", "adj", "/ˌɒb.səlˈiːt/", "lỗi thời", "outdated, archaic, defunct", "modern, current", "Unit 7"],
        ["scrutinize", "v", "/ˈskruː.tɪ.naɪz/", "xem xét kỹ lưỡng", "examine, inspect, audit", "overlook, ignore", "Unit 7"],
        ["catalyst", "n", "/ˈkæt.əl.ɪst/", "chất xúc tác", "trigger, stimulus, spark", "", "Unit 7"],
    ]
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    for idx, h in enumerate(headers):
        table.rows[0].cells[idx].text = h
    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row):
            table.rows[r_idx].cells[c_idx].text = val
    doc.save(path)


def make_sample_rich_csv(path: str) -> None:
    headers = ["term", "pos", "meaning", "synonyms", "antonyms", "deck", "section"]
    rows = [
        ["alleviate", "v", "làm giảm nhẹ", "ease; relieve; lessen", "worsen; intensify", "IELTS-W1", "reading"],
        ["coherent", "adj", "mạch lạc, chặt chẽ", "logical; consistent; clear", "incoherent; disjointed", "IELTS-W1", "reading"],
        ["detrimental", "adj", "có hại, bất lợi", "harmful; damaging; adverse", "beneficial; advantageous", "IELTS-W1", "reading"],
        ["empirical", "adj", "dựa trên thực nghiệm", "experimental; observational", "theoretical; hypothetical", "IELTS-W1", "reading"],
        ["fluctuate", "v", "dao động, biến động", "vary; oscillate; shift", "stabilize; remain steady", "IELTS-W1", "reading"],
        ["incentive", "n", "động lực, sự khuyến khích", "motivation; stimulus; spur", "deterrent; disincentive", "IELTS-W1", "writing"],
        ["marginal", "adj", "nhỏ bé, không đáng kể", "slight; minimal; minor", "substantial; significant", "IELTS-W1", "writing"],
        ["proliferate", "v", "sinh sôi, tăng nhanh", "multiply; expand; surge", "dwindle; decline", "IELTS-W1", "writing"],
        ["rigorous", "adj", "nghiêm ngặt, khắt khe", "strict; thorough; stringent", "lax; lenient", "IELTS-W1", "writing"],
        ["viable", "adj", "khả thi", "feasible; workable; practical", "unfeasible; impossible", "IELTS-W1", "writing"],
    ]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)


def make_sample_inline_txt(path: str) -> None:
    content = """Lesson 3

1. resilient (adj) /rɪˈzɪl.i.ənt/: kiên cường, bền bỉ
Syn: tough, hardy, adaptable
Ant: fragile, vulnerable
Example: Resilient teams adapt quickly when project scopes shift unexpectedly.

2. candid (adj) /ˈkæn.dɪd/: thẳng thắn, chân thật
Syn: frank, honest, outspoken
Ant: evasive, guarded
Example: She gave a candid assessment of the quarterly results.

3. bolster (v) /ˈbəʊl.stər/: củng cố, tăng cường
Syn: strengthen, reinforce, support
Ant: undermine, weaken
Example: Fresh evidence helped bolster their argument in the debate.

4. austere (adj) /ɔːˈstɪər/: giản dị, khắc khổ
Syn: stark, plain, severe
Ant: lavish, ornate
Example: The studio had an austere design with bare concrete walls.

5. hamper (v) /ˈhæm.pər/: cản trở, gây trở ngại
Syn: hinder, impede, obstruct
Ant: facilitate, assist
Example: Heavy snowfall continued to hamper rescue operations.

6. lucid (adj) /ˈluː.sɪd/: rõ ràng, minh bạch
Syn: clear, intelligible, transparent
Ant: obscure, confusing
Example: His lucid explanation made the complex proof easy to follow.

7. fervent (adj) /ˈfɜː.vənt/: nồng nhiệt, tha thiết
Syn: ardent, passionate, zealous
Ant: apathetic, indifferent
Example: They remained fervent supporters of community education.

8. prudent (adj) /ˈpruː.dənt/: thận trọng, khôn ngoan
Syn: cautious, sensible, judicious
Ant: reckless, imprudent
Example: It is prudent to keep an offline backup before running migrations.
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def make_sample_minimal_csv(path: str) -> None:
    headers = ["word", "meaning"]
    rows = [
        ["diligent", "chăm chỉ, siêng năng"],
        ["eloquent", "hùng biện, lưu loát"],
        ["frugal", "tiết kiệm, đạm bạc"],
        ["humble", "khiêm tốn"],
        ["vivid", "sinh động, rõ nét"],
    ]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)


def main() -> None:
    os.makedirs(FIXTURES_DIR, exist_ok=True)
    make_sample_table_docx(os.path.join(FIXTURES_DIR, "sample_table.docx"))
    make_sample_rich_csv(os.path.join(FIXTURES_DIR, "sample_rich.csv"))
    make_sample_inline_txt(os.path.join(FIXTURES_DIR, "sample_inline.txt"))
    make_sample_minimal_csv(os.path.join(FIXTURES_DIR, "sample_minimal.csv"))


if __name__ == "__main__":
    main()
