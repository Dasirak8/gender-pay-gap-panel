import unittest

from analysis import SCALE, summarize


def demo():
    small, large = '250 to 499', '20,000 or more'
    start = [(1, 10, small), (2, -4, small), (3, 12, large), (4, 101, large), (5, 80, small)]
    end = [(1, 0, large), (2, 2, small), (3, 12, large), (4, 105, 'Not Provided'), (6, -4, small)]
    return [(i, v * SCALE, s) for i, v, s in start], [(i, v * SCALE, s) for i, v, s in end]


class MetricTests(unittest.TestCase):
    def test_partitions_all_reports_before_computing_medians(self):
        results = summarize(*demo())['endpoints']
        start = results['2017']
        end = results['2025']
        self.assertEqual([(r['n'], r['median_gap_pct']) for r in (start['all'], start['matched'], start['only'])],
                         [(5, '12'), (4, '11'), (1, '80')])
        self.assertEqual([(r['n'], r['median_gap_pct']) for r in (end['all'], end['matched'], end['only'])],
                         [(5, '2'), (4, '7'), (1, '-4')])

    def test_pairs_are_classified_by_exact_delta_and_absolute_distance(self):
        matched = summarize(*demo())['paired']['matched']
        self.assertEqual(matched, {'n': 4, 'median_change_pp': '2', 'median_abs_change_pp': '-1',
                                   'lower_signed': 1, 'same_signed': 1, 'higher_signed': 2,
                                   'closer_to_zero': 2, 'same_distance': 1, 'farther_from_zero': 1,
                                   'baseline_positive': 3, 'positive_to_nonpositive': 1})

    def test_screen_removes_whole_pairs_and_bands_use_baseline_size(self):
        paired = summarize(*demo())['paired']
        self.assertEqual(paired['screened']['n'], 3)
        self.assertEqual(paired['screened']['median_change_pp'], '0')
        self.assertEqual(paired['by_baseline_size']['250 to 499']['n'], 2)
        self.assertEqual(paired['by_baseline_size']['20,000 or more']['n'], 2)

    def test_empty_subsets_are_explicit_and_medians_are_exact(self):
        small = '250 to 499'
        result = summarize([(1, 0, small), (2, 1, small)], [(3, 0, small), (4, 1, small)])
        self.assertEqual(result['endpoints']['2017']['all']['median_gap_pct'], '0.0000000005')
        self.assertEqual(result['endpoints']['2017']['matched'], {'n': 0, 'median_gap_pct': None})
        self.assertEqual(result['paired']['matched']['n'], 0)
        self.assertIsNone(result['paired']['matched']['median_change_pp'])
