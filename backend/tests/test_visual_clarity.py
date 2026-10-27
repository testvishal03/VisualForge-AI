import unittest

from backend.services.canvas import breathe, validate
from backend.services.visual_clarity import issues


def pill(text, at=0, delay=0, **extra):
    # Boxes, so that items placed alike are not read as one row of token pills.
    return {'type': 'box', 'x': 300, 'y': 300, 'text': text, 'at': at, 'delay': delay, **extra}


class VisualClarityTests(unittest.TestCase):
    sentences = ['Models learn from data.', 'Then they predict prices.', 'Errors get smaller.']

    def messages(self, spec):
        return [i['message'] for i in issues(validate(spec, self.sentences), self.sentences, 4)]

    def test_too_much_on_screen_at_once(self):
        crowded = {'elements': [pill(f'Data {n}', delay=n) for n in range(10)]}
        self.assertTrue(any('10 items are on screen at once' in m for m in self.messages(crowded)))
        # Earlier items taken away in time keep the screen readable.
        tidy = {'elements': [pill(f'Data {n}', at=n % 3, delay=n, out={'at': n % 3 + 1}) for n in range(10)]}
        self.assertFalse(any('on screen at once' in m for m in self.messages(tidy)))
        # A grid of plain shapes is one picture, not 25 things.
        grid = {'elements': [{'type': 'bar', 'x': 100 + 60 * (n % 5), 'y': 200 + 60 * (n // 5), 'w': 50, 'h': 40, 'at': 0} for n in range(25)]}
        self.assertEqual(self.messages(grid), [])

    def test_bursts_unsaid_and_long_labels(self):
        found = self.messages({'elements': [pill('Data', delay=0), pill('Models', delay=.2), pill('Prices', delay=.4), pill('Errors', delay=.6)]})
        self.assertTrue(any('appear within one second' in m for m in found))
        found = self.messages({'elements': [pill('Galaxy brain'), pill('Rocket fuel', delay=1), pill('Price: 300K', delay=2)]})
        self.assertTrue(any('On screen but never said: "Galaxy brain", "Rocket fuel"' in m for m in found), found)
        self.assertFalse(any('Price' in m for m in found), 'example data is not flagged')
        found = self.messages({'elements': [pill('Models learn from all of the data we give them every day')]})
        self.assertTrue(any('Too long to read in a glance' in m for m in found))
        self.assertTrue(all(m.startswith('Visual: ') for m in found))

    def test_a_row_of_token_pills_is_one_picture(self):
        tokens = [{'type': 'pill', 'x': 300 + 150 * n, 'y': 600, 'text': word, 'at': 0, 'delay': 0.3 * n}
                  for n, word in enumerate(['the', 'sky', 'is', 'blue', 'un', 'believable', 'Chef', 'Bolt', 'flipped', 'pancakes'])]
        self.assertEqual(self.messages({'elements': tokens}), [], 'not crowded, not too fast, not unexplained labels')

    def test_items_set_to_appear_together_come_in_one_by_one(self):
        rows = [{'type': 'pill', 'text': t, 't': 1.0, 'id': t.lower()} for t in ('Data', 'Model', 'Price')]
        rows.append({'type': 'arrow', 'from': 'data', 'to': 'price', 't': 1.0})
        rows.append({'type': 'pill', 'text': 'Exit soon', 't': 1.0, 'tOut': 1.9})
        beats = [{'start': 0, 'end': 5}]
        out = breathe(rows, beats)
        self.assertEqual([r['t'] for r in out[:3]], [1.0, 1.3, 1.6])
        self.assertEqual(out[3]['t'], 1.7, 'the arrow waits for both of its ends')
        self.assertEqual(out[4]['t'], 1.3, 'an item keeps at least 0.6 s on screen before its exit (it would be 1.9)')
        two = breathe([{'type': 'pill', 'text': 'A', 't': 1.0}, {'type': 'pill', 'text': 'B', 't': 1.0}], beats)
        self.assertEqual([r['t'] for r in two], [1.0, 1.0], 'two items may appear together')


if __name__ == '__main__':
    unittest.main()
