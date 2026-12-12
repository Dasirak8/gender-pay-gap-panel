import unittest
import xml.etree.ElementTree as ET

from analysis import summarize
from report import chart_svg
from test_metrics import demo


class ChartTests(unittest.TestCase):
    def test_chart_is_deterministic_and_accessible(self):
        data = summarize(*demo())
        svg = chart_svg(data)
        self.assertEqual(svg, chart_svg(data))
        root = ET.fromstring(svg)
        ns = {'s': 'http://www.w3.org/2000/svg'}
        self.assertEqual(root.attrib['aria-labelledby'], 'title desc')
        self.assertIn('2017/18', root.find('s:desc', ns).text)
        self.assertIn('2025/26', root.find('s:desc', ns).text)
        text = ' '.join(root.itertext())
        self.assertIn('All reports', text)
        self.assertIn('Matched employers', text)
        self.assertIn('Only in that year', text)
        self.assertIn('50.0%', text)
