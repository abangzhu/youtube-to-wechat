import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/check_evidence.py'
TEXT_SOURCE = 'source-transcript.txt'


def load_module():
    sys.path.insert(0, str(ROOT / 'scripts'))
    spec = importlib.util.spec_from_file_location('check_evidence', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EvidenceTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_module()

    def run_check(self, files, stage='awaiting-title', **kwargs):
        """Write files into a temp task dir, run the checker, return findings."""
        with tempfile.TemporaryDirectory() as tmp:
            for name, content in files.items():
                path = Path(tmp) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(content, bytes):
                    path.write_bytes(content)
                elif isinstance(content, (dict, list)):
                    path.write_text(json.dumps(content, ensure_ascii=False), encoding='utf-8')
                else:
                    path.write_text(content, encoding='utf-8')
            article = Path(tmp) / 'article.md'
            before = article.read_bytes()
            findings = self.module.check_evidence(article, stage=stage, **kwargs)
            self.assertEqual(article.read_bytes(), before, 'checker must be read-only')
            return findings

    def codes(self, findings):
        return sorted(f['code'] for f in findings)


class NumberTraceTests(EvidenceTestCase):
    def test_number_present_in_source_passes(self):
        findings = self.run_check({
            'article.md': '成本降到 1.99 美元，得分 94.8%。',
            TEXT_SOURCE: 'it cost 1.99 dollars and scored 94.8 percent',
        })
        self.assertEqual(findings, [])

    def test_orphan_number_is_error_after_draft_and_warning_in_draft(self):
        files = {'article.md': '准确率达到 99.7%。', TEXT_SOURCE: 'accuracy was ninety five percent'}
        by_stage = {s: self.run_check(files, s) for s in ('draft', 'awaiting-title', 'ready')}
        self.assertEqual(self.codes(by_stage['awaiting-title']), ['orphan_number'])
        self.assertEqual(by_stage['awaiting-title'][0]['severity'], 'error')
        self.assertEqual(by_stage['ready'][0]['severity'], 'error')
        self.assertEqual(by_stage['draft'][0]['severity'], 'warning')

    def test_reports_article_line_number(self):
        findings = self.run_check({'article.md': '第一行。\n\n第三行有 99.7%。', TEXT_SOURCE: 'nothing here at all'})
        self.assertEqual(findings[0]['line'], 3)

    def test_thousands_separator_and_percent_sign_are_normalised(self):
        findings = self.run_check({
            'article.md': '共有 1,053 名测试者，其中 45% 完成。',
            TEXT_SOURCE: '1053 testers; forty five percent finished',
        })
        self.assertEqual(findings, [])

    def test_chinese_units_match_english_scale_words(self):
        findings = self.run_check({
            'article.md': '估值约 15 亿美元，用户 30 万。',
            TEXT_SOURCE: 'valued at 1.5 billion dollars with 300 thousand users',
        })
        self.assertEqual(findings, [])

    def test_spelled_out_source_numbers_are_understood(self):
        findings = self.run_check({
            'article.md': '得分 94.8%，成本 350 美元，样本 4,500 个，规模 2 千万。',
            TEXT_SOURCE: 'ninety four point eight percent, three hundred and fifty dollars, forty five hundred samples, twenty million scale',
        })
        self.assertEqual([f for f in findings if f['code'] == 'orphan_number'], [])

    def test_small_integers_years_dates_times_and_versions_are_ignored(self):
        text = '2026 年 11 月 19 日，第 3 章，共 7 步，视频 12:30 处。GPT-5.6 与 H100。\n\n1. 列表序号\n'
        findings = self.run_check({'article.md': text, TEXT_SOURCE: 'unrelated words only'})
        self.assertEqual([f for f in findings if f['code'] == 'orphan_number'], [])

    def test_video_locators_are_not_quantities(self):
        findings = self.run_check({'article.md': '演讲约 15 分钟处展示了幻灯片，47 秒起开始演示。', TEXT_SOURCE: 'plain'})
        self.assertEqual([f for f in findings if f['code'] == 'orphan_number'], [])

    def test_ordinal_quantities_are_checked_but_chapter_numbers_are_not(self):
        source = {TEXT_SOURCE: 'a run takes five or fifteen minutes'}
        flagged = self.run_check({'article.md': '失败出现在第 12 分钟，共 37 次。', **source})
        self.assertEqual(self.codes(flagged), ['orphan_number', 'orphan_number'])
        chapters = self.run_check({'article.md': '见第 12 章与第 20 页、第 15 节。', **source})
        self.assertEqual([f for f in chapters if f['code'] == 'orphan_number'], [])

    def test_half_a_percent_is_understood(self):
        findings = self.run_check({'article.md': '回滚率约 0.5%。', TEXT_SOURCE: 'about half a percent of PRs'})
        self.assertEqual([f for f in findings if f['code'] == 'orphan_number'], [])

    def test_illustrative_numbers_are_allowed_only_when_declared(self):
        claim = {'id': 'i1', 'type': 'number', 'text': '80', 'basis': 'illustrative'}
        files = {'article.md': '系统只拿到 80 分时。', TEXT_SOURCE: 'plain'}
        self.assertEqual(self.codes(self.run_check(files)), ['orphan_number'])
        files['evidence.json'] = {'version': 1, 'claims': [claim]}
        self.assertEqual(self.run_check(files), [])

    def test_protected_regions_are_not_checked(self):
        text = '正文。\n\n```json\n{"cost": 777.7}\n```\n\n见 [链接](https://x.test/?t=1185) `42.5` 内容\n\n内容来源，频道「标题」，https://x.test/v?id=99999。\n'
        findings = self.run_check({'article.md': text, TEXT_SOURCE: 'plain text'})
        self.assertEqual([f for f in findings if f['code'] == 'orphan_number'], [])

    def test_numbers_in_json_values_count_but_json_numeric_offsets_do_not(self):
        source = {'segments': [{'text': 'the score was 88.1 overall', 'start': 4321.5}]}
        ok = self.run_check({'article.md': '总分 88.1。', 'source-transcript.raw.json': source})
        self.assertEqual(ok, [])
        offset = self.run_check({'article.md': '总分 4321.5。', 'source-transcript.raw.json': source})
        self.assertEqual(self.codes(offset), ['orphan_number'])

    def test_vtt_cue_timing_and_tags_are_not_evidence(self):
        vtt = 'WEBVTT\n\n00:01:23.456 --> 00:01:25.000\nit was <c>63.2</c> percent\n'
        self.assertEqual(self.run_check({'article.md': '占 63.2%。', 'a.en.vtt': vtt}), [])
        bad = self.run_check({'article.md': '占 83.4%。', 'a.en.vtt': vtt})
        self.assertEqual(self.codes(bad), ['orphan_number'])


class SourceDiscoveryTests(EvidenceTestCase):
    def test_missing_source_text_is_reported_not_silently_passed(self):
        findings = self.run_check({'article.md': '得分 94.8%。', 'transcript.md': '94.8% 在笔记里'})
        self.assertEqual(self.codes(findings), ['no_source_text'])
        self.assertEqual(findings[0]['severity'], 'error')

    def test_working_notes_are_not_source_unless_added_explicitly(self):
        files = {'article.md': '得分 94.8%。', 'transcript.md': '94.8%', TEXT_SOURCE: 'no numbers'}
        self.assertEqual(self.codes(self.run_check(files)), ['orphan_number'])
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                (Path(tmp) / name).write_text(text, encoding='utf-8')
            findings = self.module.check_evidence(
                Path(tmp) / 'article.md', stage='awaiting-title', also=[Path(tmp) / 'transcript.md'])
        self.assertEqual(findings, [])

    def test_explicit_sources_override_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'article.md').write_text('得分 94.8%。', encoding='utf-8')
            (Path(tmp) / 'custom.txt').write_text('score 94.8', encoding='utf-8')
            findings = self.module.check_evidence(
                Path(tmp) / 'article.md', stage='ready', sources=[Path(tmp) / 'custom.txt'])
        self.assertEqual(findings, [])

    def test_source_metadata_json_is_not_treated_as_spoken_evidence(self):
        files = {'article.md': '时长 3600。', 'source.json': {'duration_seconds': 3600, 'title': 'x 3600'}, TEXT_SOURCE: 'hello'}
        self.assertEqual(self.codes(self.run_check(files)), ['orphan_number'])


class LedgerTests(EvidenceTestCase):
    def ledger(self, *claims):
        return {'version': 1, 'claims': list(claims)}

    def test_slide_number_needs_local_evidence_file(self):
        claim = {'id': 'c1', 'type': 'number', 'text': '94.8%', 'basis': 'slide',
                 'locator': '16:33', 'evidence_file': 'evidence/frame-993.jpg'}
        files = {'article.md': '得分 94.8%。', TEXT_SOURCE: 'about ninety five percent',
                 'evidence.json': self.ledger(claim)}
        self.assertEqual(self.codes(self.run_check(files)), ['ledger_missing_file', 'orphan_number'])
        files['evidence/frame-993.jpg'] = b'\xff\xd8fake'
        self.assertEqual(self.run_check(files), [])

    def test_evidence_file_cannot_escape_task_dir(self):
        claim = {'id': 'c1', 'type': 'number', 'text': '94.8%', 'basis': 'slide',
                 'locator': '16:33', 'evidence_file': '../outside.jpg'}
        files = {'article.md': '得分 94.8%。', TEXT_SOURCE: 'x', 'evidence.json': self.ledger(claim)}
        self.assertIn('ledger_missing_file', self.codes(self.run_check(files)))

    def test_spoken_claim_must_really_appear_in_source(self):
        claim = {'id': 'c1', 'type': 'number', 'text': '40 倍', 'basis': 'spoken', 'locator': '03:10'}
        files = {'article.md': '快了 40 倍。', TEXT_SOURCE: 'it was faster', 'evidence.json': self.ledger(claim)}
        self.assertIn('ledger_unverified', self.codes(self.run_check(files)))

    def test_derived_number_requires_known_inputs_and_formula(self):
        base = {'id': 'c1', 'type': 'number', 'text': '6.23', 'basis': 'spoken', 'locator': '1'}
        other = {'id': 'c2', 'type': 'number', 'text': '1.99', 'basis': 'spoken', 'locator': '2'}
        derived = {'id': 'c3', 'type': 'number', 'text': '3.13', 'basis': 'derived',
                   'derived_from': ['c1', 'c2'], 'formula': '6.23 / 1.99'}
        source = 'cost 6.23 versus 1.99'
        good = self.run_check({'article.md': '约 3.13 倍。', TEXT_SOURCE: source,
                               'evidence.json': self.ledger(base, other, derived)})
        self.assertEqual(good, [])
        no_formula = {**derived, 'formula': ''}
        unknown = {**derived, 'derived_from': ['c1', 'c9']}
        for bad in (no_formula, unknown):
            result = self.run_check({'article.md': '约 3.13 倍。', TEXT_SOURCE: source,
                                     'evidence.json': self.ledger(base, other, bad)})
            self.assertIn('ledger_invalid', self.codes(result))

    def test_conflict_requires_resolution(self):
        claim = {'id': 'c1', 'type': 'number', 'text': '94.8%', 'basis': 'spoken', 'locator': '1',
                 'conflict': {'other': '口播约 95%'}}
        files = {'article.md': '得分 94.8%。', TEXT_SOURCE: '94.8 percent', 'evidence.json': self.ledger(claim)}
        self.assertIn('ledger_invalid', self.codes(self.run_check(files)))

    def test_external_basis_needs_reference(self):
        claim = {'id': 'e1', 'type': 'entity', 'text': 'Retrieval-Augmented Generation', 'basis': 'external'}
        files = {'article.md': '这就是 Retrieval-Augmented Generation。', TEXT_SOURCE: 'rag', 'evidence.json': self.ledger(claim)}
        self.assertIn('ledger_invalid', self.codes(self.run_check(files)))
        claim['source_ref'] = 'https://example.com/rag'
        self.assertEqual(self.run_check(files), [])

    def test_malformed_or_duplicate_ledger_is_reported(self):
        files = {'article.md': '正文。', TEXT_SOURCE: 'x', 'evidence.json': '{not json'}
        self.assertEqual(self.codes(self.run_check(files)), ['ledger_invalid'])
        dup = {'id': 'c1', 'type': 'number', 'text': '5.5', 'basis': 'spoken', 'locator': '1'}
        files['evidence.json'] = self.ledger(dup, dup)
        files[TEXT_SOURCE] = '5.5'
        self.assertIn('ledger_invalid', self.codes(self.run_check(files)))


class QuoteTests(EvidenceTestCase):
    QUOTE = '我们一周内就把成本降了九成'

    def test_unbacked_direct_quote_is_flagged(self):
        findings = self.run_check({'article.md': f'他说：「{self.QUOTE}」。', TEXT_SOURCE: 'we cut costs a lot'})
        self.assertEqual(self.codes(findings), ['unbacked_quote'])

    def test_quote_verbatim_in_chinese_source_passes(self):
        findings = self.run_check({'article.md': f'他说：「{self.QUOTE}」。', TEXT_SOURCE: f'……{self.QUOTE}，真的。'})
        self.assertEqual(findings, [])

    def test_translated_quote_is_backed_by_ledger_original(self):
        claim = {'id': 'q1', 'type': 'quote', 'text': self.QUOTE, 'zh': self.QUOTE, 'basis': 'spoken',
                 'locator': '12:03', 'source_text': 'we cut our costs by ninety percent in a week'}
        files = {'article.md': f'他说：「{self.QUOTE}」。',
                 TEXT_SOURCE: 'Well, we cut our costs by ninety percent in a week, honestly.',
                 'evidence.json': {'version': 1, 'claims': [claim]}}
        self.assertEqual(self.run_check(files), [])
        files[TEXT_SOURCE] = 'we cut our costs somewhat'
        self.assertIn('ledger_unverified', self.codes(self.run_check(files)))

    def test_short_quoted_terms_are_not_treated_as_quotations(self):
        findings = self.run_check({'article.md': '他把这叫作「产品表演」。', TEXT_SOURCE: 'x'})
        self.assertEqual(findings, [])


class EntityTests(EvidenceTestCase):
    def test_entity_orphan_is_always_a_warning(self):
        findings = self.run_check({'article.md': '他用了 Pinecone 数据库。', TEXT_SOURCE: 'we used a vector store'}, 'ready')
        self.assertEqual(self.codes(findings), ['orphan_entity'])
        self.assertEqual(findings[0]['severity'], 'warning')

    def test_entity_matching_ignores_case_spacing_and_punctuation(self):
        findings = self.run_check({
            'article.md': '测试了 GLM 5.3 Flash 与 Claude Code。',
            TEXT_SOURCE: 'glm53 flash was cheaper than claude code',
        })
        self.assertEqual([f for f in findings if f['code'] == 'orphan_entity'], [])


class VersionedNameTests(EvidenceTestCase):
    def test_name_with_spaced_version_is_checked_as_a_name_not_a_quantity(self):
        ok = self.run_check({'article.md': '测试了 GLM 5.3 Flash。', TEXT_SOURCE: 'glm53 flash was cheap'})
        self.assertEqual(ok, [])

    def test_wrong_version_of_a_name_is_flagged(self):
        findings = self.run_check({'article.md': 'Opus 5.5 表现更好。', TEXT_SOURCE: 'Opus 4.5 did better'})
        self.assertEqual(self.codes(findings), ['orphan_entity'])
        self.assertIn('Opus 5.5', findings[0]['message'])


class CliTests(EvidenceTestCase):
    def run_cli(self, article_text, source_text, *args):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'article.md').write_text(article_text, encoding='utf-8')
            (Path(tmp) / TEXT_SOURCE).write_text(source_text, encoding='utf-8')
            return subprocess.run(
                [sys.executable, str(SCRIPT), str(Path(tmp) / 'article.md'), *args],
                capture_output=True, text=True)

    def test_exit_code_and_summary_for_errors(self):
        result = self.run_cli('得分 99.7%。', 'no numbers', '--stage', 'awaiting-title')
        self.assertEqual(result.returncode, 1)
        self.assertIn('orphan_number', result.stdout)
        self.assertIn('可追溯性', result.stdout)

    def test_check_article_summary_disclaims_fact_checking(self):
        with tempfile.TemporaryDirectory() as tmp:
            article = Path(tmp) / 'article.md'
            article.write_text('正文。\n\n内容来源，用户提供的文本。\n', encoding='utf-8')
            result = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/check_article.py'), str(article), '--stage', 'awaiting-title'],
                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('不核对事实', result.stdout)
        self.assertIn('check_evidence.py', result.stdout)

    def test_clean_run_exits_zero_and_json_is_parseable(self):
        result = self.run_cli('得分 94.8%。', '94.8', '--format', 'json')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)['errors'], 0)


class ParsingHelperTests(EvidenceTestCase):
    def test_spelled_number_parser(self):
        import evidence_text
        parse = evidence_text.spelled_values
        self.assertIn(94.8, parse('ninety-four point eight percent'))
        self.assertIn(1.99, parse('one point nine nine'))
        self.assertIn(1500.0, parse('fifteen hundred users'))
        self.assertIn(2026.0, parse('two thousand twenty six'))
        self.assertIn(350.0, parse('three hundred and fifty'))
        self.assertEqual(parse('no numbers here, and the end'), set())


if __name__ == '__main__':
    unittest.main()
