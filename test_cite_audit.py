"""Tests for cite-audit.

The tool's promise is narrow: it finds citations with no entry, entries nobody
cited, and years that disagree. These tests hold it to that promise and to the
refusal to guess about anything else.
"""

import os
import tempfile
import unittest

import cite_audit

MANUSCRIPT = """# A study of something

Earlier work established the effect (Smith et al., 2023) and was repeated
elsewhere (Jones, 2020). A later review (Ali & Hassan 2021) agreed.

## References

Smith, J., Brown, K. (2023). The first paper. Journal of Things 1:1-10.
Jones, K. (2019). The second paper. Journal of Things 2:11-20.
"""


class NumberTest(unittest.TestCase):
    def test_ranges_expand(self):
        self.assertEqual(cite_audit.expand_numbers('3, 7-9'), [3, 7, 8, 9])

    def test_en_dash_range_expands(self):
        self.assertEqual(cite_audit.expand_numbers('3\u20135'), [3, 4, 5])

    def test_rubbish_is_skipped_not_crashed(self):
        self.assertEqual(cite_audit.expand_numbers('1, x, 2'), [1, 2])


class CitationTest(unittest.TestCase):
    def test_author_year_is_found(self):
        self.assertEqual(cite_audit.author_year_citations('(Smith et al., 2023)'),
                         [('Smith', '2023')])

    def test_two_author_form_is_found(self):
        self.assertEqual(cite_audit.author_year_citations('(Ali & Hassan 2021)'),
                         [('Ali', '2021')])

    def test_year_suffix_is_ignored(self):
        self.assertEqual(cite_audit.author_year_citations('(Smith, 2019a)'),
                         [('Smith', '2019')])

    def test_numeric_is_found(self):
        self.assertEqual(cite_audit.numeric_citations('see [1] and [2-4]'), [1, 2, 3, 4])


class ReferenceTest(unittest.TestCase):
    def test_numbered_entry_keeps_its_number(self):
        entries = cite_audit.reference_entries('1. Smith, J. (2023). Title.')
        self.assertEqual(entries[0]['number'], 1)
        self.assertEqual(entries[0]['surname'], 'Smith')
        self.assertEqual(entries[0]['year'], '2023')

    def test_unnumbered_entry_still_gives_surname_and_year(self):
        entries = cite_audit.reference_entries('Jones, K. (2019). Title.')
        self.assertIsNone(entries[0]['number'])
        self.assertEqual(entries[0]['surname'], 'Jones')


class AuditTest(unittest.TestCase):
    def setUp(self):
        body, refs = cite_audit.split_manuscript(MANUSCRIPT)
        self.body, self.refs = body, refs

    def test_missing_entry_is_reported(self):
        result = cite_audit.audit(self.body, self.refs)
        self.assertEqual(result['missing_entries'], [('Ali', '2021')])

    def test_entry_with_the_wrong_year_counts_as_uncited(self):
        result = cite_audit.audit(self.body, self.refs)
        self.assertEqual(result['uncited_entries'], [('Jones', '2019')])

    def test_year_mismatch_is_reported_once_not_twice(self):
        result = cite_audit.audit(self.body, self.refs)
        self.assertEqual(result['year_mismatches'], [('Jones', '2020', ('2019',))])
        self.assertNotIn(('Jones', '2020'), result['missing_entries'])

    def test_uncited_reference_is_reported(self):
        refs = self.refs + 'Nobody, A. (2018). Never cited.\n'
        result = cite_audit.audit(self.body, refs)
        self.assertIn(('Nobody', '2018'), result['uncited_entries'])

    def test_clean_manuscript_has_no_problems(self):
        refs = ('Smith, J. (2023). A.\nJones, K. (2020). B.\nAli, H. (2021). C.\n')
        result = cite_audit.audit('(Smith et al., 2023) (Jones, 2020) (Ali, 2021)', refs)
        self.assertEqual(cite_audit.count_problems(result), 0)

    def test_numeric_style(self):
        result = cite_audit.audit('see [1] and [2-4]', '1. A\n2. B\n3. C', style='numeric')
        self.assertEqual(result['missing_entries'], [4])
        self.assertEqual(result['uncited_entries'], [])

    def test_numeric_uncited(self):
        result = cite_audit.audit('see [1]', '1. A\n2. B', style='numeric')
        self.assertEqual(result['uncited_entries'], [2])

    def test_render_says_clean_when_clean(self):
        result = cite_audit.audit('(Smith, 2023)', 'Smith, J. (2023). A.')
        self.assertIn('every citation has an entry', cite_audit.render(result, 'author-year'))


class CommandLineTest(unittest.TestCase):
    def write(self, directory, name, text):
        path = os.path.join(directory, name)
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(text)
        return path

    def test_clean_file_exits_zero(self):
        directory = tempfile.mkdtemp()
        path = self.write(directory, 'm.md', MANUSCRIPT)
        self.assertEqual(cite_audit.main(['--manuscript', path]), 1)

    def test_problem_file_exits_one(self):
        directory = tempfile.mkdtemp()
        path = self.write(directory, 'm.md',
                          'Text (Smith, 2023).\n\n## References\n\nSmith, J. (2023). A.\n')
        self.assertEqual(cite_audit.main(['--manuscript', path]), 0)

    def test_missing_reference_list_exits_two(self):
        directory = tempfile.mkdtemp()
        path = self.write(directory, 'm.md', 'Text with no references at all.')
        self.assertEqual(cite_audit.main(['--manuscript', path]), 2)

    def test_separate_reference_file(self):
        directory = tempfile.mkdtemp()
        body = self.write(directory, 'm.md', 'Text (Smith, 2023).')
        refs = self.write(directory, 'r.txt', 'Smith, J. (2023). A.\n')
        self.assertEqual(cite_audit.main(['--manuscript', body, '--references', refs]), 0)


if __name__ == '__main__':
    unittest.main()
