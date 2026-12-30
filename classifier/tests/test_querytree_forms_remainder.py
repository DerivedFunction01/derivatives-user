"""Parity controls for the querytree Step 5 remainder lane.

Expected values in this file were recorded from the base
implementation at 0e5b1c7 (the Steps 2 to 4 gate-green tip),
before the B-14 and E-08 cures landed in patterns.decompose
and pairs.fold_round. Fixtures are fictional and minimal:
each decompose case is the smallest sentence deciding the
behavior its name states, and the fold round is the standing
fold fixture's rows plus one document, the smallest set on
which several anchors fold across passes, a budget stop
lands mid-round, and a resume has folded progress to read.
"""
import pathlib
import tempfile

from classifier.querytree import __main__ as engine_main
from classifier.querytree import pairs as pairs_mod
from classifier.querytree import patterns as patterns_mod
from classifier.querytree.db import Writer

WIDTHS = {3, 4, 5, 6, 8, 10, 16, 18, 20}
NODE = {"form_id": "fx_t", "class": "fx",
        "legs": [{"kind": "phrase", "phrase": "velvet harbor"}]}
NODE_RC = {"form_id": "fx_r", "risk_class": "fxr",
           "legs": [{"kind": "phrase", "phrase": "copper meadow"}]}
EMPTY_ANCHOR_NODE = {"form_id": "fx_e", "class": "fx",
                     "legs": [{"kind": "phrase", "phrase": ""}]}
NO_LEG_NODE = {"form_id": "fx_n", "class": "fx", "legs": []}

ROWS = [
    {"doc": 0, "text": "The company entered into interest rate "
                       "swaps and foreign currency forwards."},
    {"doc": 1, "text": "Credit default swaps were not designated "
                       "as hedges during the period."},
    {"doc": 2, "text": "The company used interest rate swaps and "
                       "credit default swaps to manage risk."},
]


CASES = [
    ('full', "we periodically enter into forward velvet harbor contracts", NODE, {"foreign"}, WIDTHS, {},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:3d74a9f252',
      'granularity': 'sentence',
      'legs': [{'kind': 'token', 'token': 'periodically'},
               {'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
      'measured_widths': [0, 1],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                            {'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'velvet harbor contracts'}]},
      'pattern_widths': [3, 3]}),
    ('modality_absent', "we enter into forward velvet harbor contracts", NODE, set(), WIDTHS, {},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:24c48dd4ef',
      'granularity': 'sentence',
      'legs': [{'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
      'measured_widths': [1],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'velvet harbor contracts'}]},
      'pattern_widths': [3]}),
    ('rightmost_verb', "we use and use velvet harbor contracts", NODE, set(), WIDTHS, {},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:95eb946cc3',
      'granularity': 'sentence',
      'legs': [{'kind': 'phrase', 'phrase': 'use'},
               {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
      'measured_widths': [0],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'verb', 'text': 'use'},
                            {'slot': 'core', 'text': 'velvet harbor contracts'}]},
      'pattern_widths': [3]}),
    ('longer_verb_wins', "we periodically enter into velvet harbor contracts", NODE, set(), WIDTHS, {},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:c15edd653f',
      'granularity': 'sentence',
      'legs': [{'kind': 'token', 'token': 'periodically'},
               {'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
      'measured_widths': [0, 0],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                            {'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'velvet harbor contracts'}]},
      'pattern_widths': [3, 3]}),
    ('snap_failure', "we enter into one two three four five velvet harbor contracts", NODE, set(), {3}, {},
     None),
    ('prefix_suffix', "we may use sparkle velvet harbor contracts", NODE, {"sparkle"}, WIDTHS, {},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:20e711236d',
      'granularity': 'sentence',
      'legs': [{'kind': 'token', 'token': 'may'},
               {'kind': 'phrase', 'phrase': 'use'},
               {'kind': 'phrase', 'phrase': 'sparkle velvet harbor contracts'}],
      'measured_widths': [0, 0],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'modality', 'text': 'may'},
                            {'slot': 'verb', 'text': 'use'},
                            {'slot': 'core',
                             'text': 'sparkle velvet harbor contracts'}]},
      'pattern_widths': [3, 3]}),
    ('verb_absent', "we periodically hold velvet harbor contracts", NODE, set(), WIDTHS, {},
     None),
    ('doc_grain', "we periodically enter into forward velvet harbor contracts", NODE, {"foreign"}, WIDTHS, {"grain": "doc"},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:894d1b5f09',
      'granularity': 'doc',
      'legs': [{'kind': 'token', 'token': 'periodically'},
               {'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
      'measured_widths': [0, 1],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                            {'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'velvet harbor contracts'}]},
      'pattern_widths': [3, 3]}),
    ('paragraph_grain', "we periodically enter into forward velvet harbor contracts", NODE, {"foreign"}, WIDTHS, {"grain": "paragraph", "window_ends": ["item 7a", "item 8"]},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:ae367d6618',
      'granularity': 'paragraph',
      'legs': [{'kind': 'token', 'token': 'periodically'},
               {'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
      'measured_widths': [0, 1],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                            {'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'velvet harbor contracts'}]},
      'pattern_widths': [3, 3],
      'window_ends': ['item 7a', 'item 8']}),
    ('list_widths_unsorted', "we enter into one two three velvet harbor contracts", NODE, set(), [20, 3, 10, 5], {},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:d99027cf31',
      'granularity': 'sentence',
      'legs': [{'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
      'measured_widths': [3],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'velvet harbor contracts'}]},
      'pattern_widths': [3]}),
    ('tuple_widths', "we enter into one two velvet harbor contracts", NODE, set(), (8, 4), {},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:e7b0ee71b4',
      'granularity': 'sentence',
      'legs': [{'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
      'measured_widths': [2],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'velvet harbor contracts'}]},
      'pattern_widths': [4]}),
    ('risk_class_node', "we periodically enter into copper meadow coverage", NODE_RC, set(), WIDTHS, {},
     {'bound': False,
      'class': 'fxr',
      'delta': 'pattern',
      'form_id': 'fx_r:pattern:9918442677',
      'granularity': 'sentence',
      'legs': [{'kind': 'token', 'token': 'periodically'},
               {'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'copper meadow'}],
      'measured_widths': [0, 0],
      'negations': [],
      'parent': 'fx_r',
      'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                            {'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'copper meadow'}]},
      'pattern_widths': [3, 3]}),
    ('empty_anchor', "we periodically enter into anything at all", EMPTY_ANCHOR_NODE, set(), WIDTHS, {},
     None),
    ('no_legs', "we periodically enter into velvet harbor contracts", NO_LEG_NODE, set(), WIDTHS, {},
     None),
    ('anchor_absent', "we periodically enter into distant fields", NODE, set(), WIDTHS, {},
     None),
    ('suffix_absent_core_only', "we may enter into velvet harbor", NODE, set(), WIDTHS, {},
     {'bound': False,
      'class': 'fx',
      'delta': 'pattern',
      'form_id': 'fx_t:pattern:314926e44e',
      'granularity': 'sentence',
      'legs': [{'kind': 'token', 'token': 'may'},
               {'kind': 'phrase', 'phrase': 'enter into'},
               {'kind': 'phrase', 'phrase': 'velvet harbor'}],
      'measured_widths': [0, 0],
      'negations': [],
      'parent': 'fx_t',
      'pattern': {'slots': [{'slot': 'modality', 'text': 'may'},
                            {'slot': 'verb', 'text': 'enter into'},
                            {'slot': 'core', 'text': 'velvet harbor'}]},
      'pattern_widths': [3, 3]}),
]

SNAPS_FROM_SET_WIDTHS = [3, 3, 3, 3, 4, 5, 6, 8, 8, 10, 10, 16, 16, 16, 16, 16, 16, 18, 18, 20, 20, None]
SNAPS_FROM_LIST_WIDTHS = [3, 3, 3, 3, 5, 5, 10, 10, 10, 10, 10, 20, 20, 20, 20, 20, 20, 20, 20, 20, 20, None]
SNAP_EMPTY_WIDTHS = None
SNAP_EXACT_WIDTH = 5

INTERLEAVED_WIDTHS = [WIDTHS, {3}, [20, 3, 10, 5], WIDTHS]
INTERLEAVED_PIN = [
    ('fx_t:pattern:88fc48fe13', (4,), (4,)), None,
    ('fx_t:pattern:fedebbcf13', (5,), (4,)), ('fx_t:pattern:88fc48fe13', (4,), (4,)),
]

FOLD_FULL_YIELDS = [{'anchor': 'currency', 'pairs': 4, 'total': 4},
 {'anchor': 'designated', 'pairs': 2, 'total': 6},
 {'anchor': 'foreign', 'pairs': 3, 'total': 9},
 {'anchor': 'forwards', 'pairs': 5, 'total': 14},
 {'anchor': 'hedges', 'pairs': 2, 'total': 16},
 {'anchor': 'not', 'pairs': 2, 'total': 18},
 {'anchor': 'risk', 'pairs': 4, 'total': 22},
 {'anchor': 'to', 'pairs': 4, 'total': 26},
 {'anchor': 'used', 'pairs': 4, 'total': 30},
 {'anchor': 'and', 'pairs': 7, 'total': 37},
 {'anchor': 'credit', 'pairs': 2, 'total': 39},
 {'anchor': 'default', 'pairs': 4, 'total': 43},
 {'anchor': 'interest', 'pairs': 5, 'total': 48},
 {'anchor': 'rate', 'pairs': 7, 'total': 55},
 {'anchor': 'swaps', 'pairs': 9, 'total': 64}]
FOLD_FULL_FACE = {'anchors_folded': 15,
 'anchors_resumed': 0,
 'anchors_total': 124,
 'budget': 500,
 'budget_stopped': False,
 'pairs_folded': 64,
 'round': 'r1',
 'statistics_face': 'frame'}
FOLD_FULL_APPEND_ORDER = [
    ('dispatch', 'currency', 4), ('frontier', '5494738fda031ae998f322f7cdb4506a1c5241802e8cb185e7b098a68f402353'), ('frontier', '6e36dbebdd7b60f9ee283e1ae76f3abd4da65da20c6c87a51dbb41defd604003'),
    ('frontier', 'd8e42da2ecb9df91b488bc488fc61c6ead887da9358ef1bd9dbccfbefc319686'), ('frontier', 'fcba5a2b55ab0b6abcf836362e79f748c0adf7c18db37eadab2058879187d0d4'), ('dispatch', 'designated', 2),
    ('frontier', '1324d942a9fec4ffbff0789d9d3a9388430c10b8e18eebf8b929cbea7a31e248'), ('frontier', '96d556ab790ac46f281f41fca4b58946547f40c47d0237b97e5955d485aed31a'), ('dispatch', 'foreign', 3),
    ('frontier', '3792d5b64f6c9b13c202783ee431965c7945d5eacbda65cba3aac3f2bdc4fdb1'), ('frontier', '6335d18b85025a64eb64108a62e5d1f649b991af73a05c1fdd6ca5dcc6d21fe4'), ('frontier', 'eef00f5cfce4e0b4a967b27567e9cf65ee209861b4e0523e1fd452366ce3b3f9'),
    ('dispatch', 'forwards', 5), ('frontier', '5d19ab1fee74d747843b185924e860dda104cb216a1ab479495c0b9a416354a6'), ('frontier', 'ce1f6558186a90fa63c84c65179571220fb815f973ef7bd2ca458b7041573752'),
    ('frontier', 'e9ed36f36fe60da9e3f255d431e07b092c38812abcd480cfa70df1dc98e2dee2'), ('frontier', 'f5d3906b2d5e92bb1ab691d2709392d422378f5b1106a300a423bf1d09672fd4'), ('frontier', 'ff730b65cc61e1ca1124f4b274fb9728aa26cbb5d48d587d65018aaa7f86dba6'),
    ('dispatch', 'hedges', 2), ('frontier', '3db468eb13ecd2a8ebf818f5135232ccc4c07c409ca1d60a434c8385136aebd2'), ('frontier', 'e4aac4678ad7c04a31b67d0a9506e1cc456f0b416bd9bb7c9049089d7125fd9c'),
    ('dispatch', 'not', 2), ('frontier', '04bc1ff516e9f841142470f1d2cd3639461ad6af4a1190bcb040b0cf12acb1ba'), ('frontier', '89f8db7bb09b2f85254ec5cb0e7315a670c522aa6449172472aae0deedbf6ec4'),
    ('dispatch', 'risk', 4), ('frontier', '73b7cc72b058800d535baafec313bbc5916ad7e99a4af5c9b04df9a20b7e5eee'), ('frontier', '8bc54a62d6b4472558eaa3b7491da129bd887ee9a1e78526c2db314137a59e33'),
    ('frontier', 'af6604ee3814f225869004f5cab0626ca5819937aab38381f03bde71918cf454'), ('frontier', 'faac1277de9dda3ebc62d8b35dd62f1215dc052da9d8b13552cda146d6e702f5'), ('dispatch', 'to', 4),
    ('frontier', '295c749db4d47cdcfac7b1bd3f6e33592248be6522e8b833244fea30a9b7bb97'), ('frontier', '62c9443be56173e4e2c4bb65968602096c137a740272d308f5f81dcbae707586'), ('frontier', '708257c528ff0bdaa197fd7cf41b99e37847be5e02e413a86714cced9a80e2ef'),
    ('frontier', 'b1460e71013d5b524cafd9e4c53d44705665bef8a0696ec7ea40df4e7913d5d1'), ('dispatch', 'used', 4), ('frontier', '0483446854273dd0ebddfb7d38ac71906709a1f4b2bc847c1fd8d3206c9cac43'),
    ('frontier', '495b44ac0e4aa4914c8cadc294175181867910b4f908605f7420eb34dbc70297'), ('frontier', '5ace09d3e143e17ce2c946f3d2f6d18383499e67329715ddcb5728a1eb85c8cd'), ('frontier', 'c65d66580733d3060e065c75645174bee73a95819a134719eb9c6a7b096ef970'),
    ('dispatch', 'and', 7), ('frontier', '3dd4cf745b32b58c2bd5b231ebe8863c0e0421fd599c89b6864f70486254f10e'), ('frontier', '55670cf4e63afd68f845ad20933bc68ed554cd895cb6e6a88bb1742a4dc66876'),
    ('frontier', '5670652a1dee91988a3d22d3c223f7b455fa572e0b5efc01725f9bdcc2996c12'), ('frontier', '580c0a17a5b954ae226795d3a2dc8f8016142a0d28c71fe639930ad9ba66f76e'), ('frontier', '8e674cb68dac44ebdae44e01049633198bea7e7ebb64f96a15b376c4eaabd74a'),
    ('frontier', 'd5cc7d882b923652fc5bf885baf50b834a701ce562ad24821207b1e4a3818fc8'), ('frontier', 'f208ec46320291d0cbd027fdaad22c5da1d4e809c0f6d3e99b7f1eb8073fe2b4'), ('dispatch', 'credit', 2),
    ('frontier', '69f2c0f44611d476ee9f66f64ad42a5351b3467782b79f2a45a878f22876d70e'), ('frontier', 'd630e68fe3b78d6521d8d712f790ff393a996bf9d20d1bddc109c2719e9b8251'), ('dispatch', 'default', 4),
    ('frontier', '877631d8b423f32fd5df3d4ad0111356ed5260263f7f2e55507c2bdc255f9c90'), ('frontier', 'c7a2a88bce89ef5516bffc1567911fcaf2437b3cd2a6cf435d6acab55688425c'), ('frontier', 'fc357e147f52c5e0cd3053042cf4b30657eb9f747d546f7201ca355d599e0ce8'),
    ('frontier', 'fe4dc1e0d17671685e57a3ce8a60839694e23d88e91e9ac34cbaca6d26f3e282'), ('dispatch', 'interest', 5), ('frontier', '2052c4783332ff2d9cc4f26dc0db3c73672db578f71b387e6d1e01859cb508d1'),
    ('frontier', '2e72060b082e59f278537a47244741a0f61f4e7f1c9135e2027c718ffefe900d'), ('frontier', '36d1dd96d5d1f4e6aa0b8e2fd2a35cdffd3d80de290c1431de501bc01937100e'), ('frontier', '4e9a59a9cd2f167c09a0fe579a9a4fa99545208abf856fe2e3264c24fb0ad53a'),
    ('frontier', '599883936f08001c51fe3081fce998849fb53bb435ead7b34efdae87615d9df7'), ('dispatch', 'rate', 7), ('frontier', '211de9abe89ff78affc1a6d901b8f32055e894e15f4408f0e4938f014f93710f'),
    ('frontier', '5c87913c635a86e84d8b6e1a68bf086022da4a2b28a572d0c240550a7f2a8c42'), ('frontier', 'af517b4033a1f5da575926e6fb2e6f00d7f959cc79e053aea7cc775580d538d6'), ('frontier', 'b3a6a0040c2d5b51cce932814adc2ef43791d97a87cff6015c14670c1f38c9dd'),
    ('frontier', 'b5a2dcc06a45ac28158a2d9ff93b6449d750e9ec91d2224479e9a5aff75ab319'), ('frontier', 'd392fa548724caeb3f825782b072ea9e62707435260ab4c97a9d8eb7a10d523d'), ('frontier', 'ee390882e84848403781b4f73ea83a92316080a6e82ffb3755e364e5616d4cfc'),
    ('dispatch', 'swaps', 9), ('frontier', '24ef6726fae85010dca010b64ee22d306fb11ce4b9efce98b63183ee3d0af42b'), ('frontier', '29a4e04ce296300083da6b22cb0b0e601c6714f9f36236422fc362e3cf2a1c5e'),
    ('frontier', '2d97bcb3e48cad2a6111b08c1d3d78917fc3e50024102c5da29bedc4f464a713'), ('frontier', '7fdd976d86dbff12a6c91cd23cf4789a4059068e57122186e6251228d7872e22'), ('frontier', 'bae59ed130b0ac3a09d1bba66231aacf482b642c9bf1cda0d7581127a06b4396'),
    ('frontier', 'c4e82ac02945336f1c99bffc7718038c81022e580cf12aeee9faeec7a2a2fb45'), ('frontier', 'd7eb7413224092344281d4d22bad66099009d8c114a2b734e18b15d11fee32e7'), ('frontier', 'db2a3093a124e54e6589283d92fe11632e24b4eadddce2388471b8ed44cd7a71'),
    ('frontier', 'dcbc3e7c6b4d2d4fb371e1efc0b186ff6c8059e6fb1201b46d04e3daae47069a'),
]
FOLD_FULL_PAIR_RECORDS = {
    '0483446854273dd0ebddfb7d38ac71906709a1f4b2bc847c1fd8d3206c9cac43':
        ('used', 'interest rate', 3, 1, 1, ('interest rate',)),
    '04bc1ff516e9f841142470f1d2cd3639461ad6af4a1190bcb040b0cf12acb1ba':
        ('not', 'credit default swaps', 3, 1, 1, ('credit default swaps',)),
    '1324d942a9fec4ffbff0789d9d3a9388430c10b8e18eebf8b929cbea7a31e248':
        ('designated', 'credit', 5, 1, 1, ('credit',)),
    '2052c4783332ff2d9cc4f26dc0db3c73672db578f71b387e6d1e01859cb508d1':
        ('interest', 'credit default swaps', 4, 1, 1, ('credit default swaps',)),
    '211de9abe89ff78affc1a6d901b8f32055e894e15f4408f0e4938f014f93710f':
        ('rate', 'credit default swaps', 3, 1, 1, ('credit default swaps',)),
    '24ef6726fae85010dca010b64ee22d306fb11ce4b9efce98b63183ee3d0af42b':
        ('swaps', 'credit', 3, 3, 2, ('credit',)),
    '295c749db4d47cdcfac7b1bd3f6e33592248be6522e8b833244fea30a9b7bb97':
        ('to', 'credit default swaps', 3, 1, 1, ('credit default swaps',)),
    '29a4e04ce296300083da6b22cb0b0e601c6714f9f36236422fc362e3cf2a1c5e':
        ('swaps', 'foreign currency forwards', 3, 1, 1, ('foreign currency forwards',)),
    '2d97bcb3e48cad2a6111b08c1d3d78917fc3e50024102c5da29bedc4f464a713':
        ('swaps', 'interest rate swaps', 3, 2, 2, ('interest rate swaps',)),
    '2e72060b082e59f278537a47244741a0f61f4e7f1c9135e2027c718ffefe900d':
        ('interest', 'foreign currency', 4, 1, 1, ('foreign currency',)),
    '36d1dd96d5d1f4e6aa0b8e2fd2a35cdffd3d80de290c1431de501bc01937100e':
        ('interest', 'credit', 4, 1, 1, ('credit',)),
    '3792d5b64f6c9b13c202783ee431965c7945d5eacbda65cba3aac3f2bdc4fdb1':
        ('foreign', 'currency', 3, 1, 1, ('currency',)),
    '3db468eb13ecd2a8ebf818f5135232ccc4c07c409ca1d60a434c8385136aebd2':
        ('hedges', 'credit default swaps', 5, 1, 1, ('credit default swaps',)),
    '3dd4cf745b32b58c2bd5b231ebe8863c0e0421fd599c89b6864f70486254f10e':
        ('and', 'credit', 3, 1, 1, ('credit',)),
    '495b44ac0e4aa4914c8cadc294175181867910b4f908605f7420eb34dbc70297':
        ('used', 'interest rate swaps', 3, 1, 1, ('interest rate swaps',)),
    '4e9a59a9cd2f167c09a0fe579a9a4fa99545208abf856fe2e3264c24fb0ad53a':
        ('interest', 'foreign currency forwards', 4, 1, 1, ('foreign currency forwards',)),
    '5494738fda031ae998f322f7cdb4506a1c5241802e8cb185e7b098a68f402353':
        ('currency', 'foreign currency', 3, 1, 1, ('foreign currency',)),
    '55670cf4e63afd68f845ad20933bc68ed554cd895cb6e6a88bb1742a4dc66876':
        ('and', 'foreign currency forwards', 3, 1, 1, ('foreign currency forwards',)),
    '5670652a1dee91988a3d22d3c223f7b455fa572e0b5efc01725f9bdcc2996c12':
        ('and', 'currency', 3, 1, 1, ('currency',)),
    '580c0a17a5b954ae226795d3a2dc8f8016142a0d28c71fe639930ad9ba66f76e':
        ('and', 'interest rate swaps', 3, 2, 2, ('interest rate swaps',)),
    '599883936f08001c51fe3081fce998849fb53bb435ead7b34efdae87615d9df7':
        ('interest', 'currency', 5, 1, 1, ('currency',)),
    '5ace09d3e143e17ce2c946f3d2f6d18383499e67329715ddcb5728a1eb85c8cd':
        ('used', 'credit default swaps', 5, 1, 1, ('credit default swaps',)),
    '5c87913c635a86e84d8b6e1a68bf086022da4a2b28a572d0c240550a7f2a8c42':
        ('rate', 'foreign currency forwards', 3, 1, 1, ('foreign currency forwards',)),
    '5d19ab1fee74d747843b185924e860dda104cb216a1ab479495c0b9a416354a6':
        ('forwards', 'foreign currency', 3, 1, 1, ('foreign currency',)),
    '62c9443be56173e4e2c4bb65968602096c137a740272d308f5f81dcbae707586':
        ('to', 'interest rate', 6, 1, 1, ('interest rate',)),
    '6335d18b85025a64eb64108a62e5d1f649b991af73a05c1fdd6ca5dcc6d21fe4':
        ('foreign', 'interest rate', 3, 1, 1, ('interest rate',)),
    '69f2c0f44611d476ee9f66f64ad42a5351b3467782b79f2a45a878f22876d70e':
        ('credit', 'interest rate', 3, 1, 1, ('interest rate',)),
    '6e36dbebdd7b60f9ee283e1ae76f3abd4da65da20c6c87a51dbb41defd604003':
        ('currency', 'interest rate swaps', 3, 1, 1, ('interest rate swaps',)),
    '708257c528ff0bdaa197fd7cf41b99e37847be5e02e413a86714cced9a80e2ef':
        ('to', 'credit', 3, 1, 1, ('credit',)),
    '73b7cc72b058800d535baafec313bbc5916ad7e99a4af5c9b04df9a20b7e5eee':
        ('risk', 'credit', 5, 1, 1, ('credit',)),
    '7fdd976d86dbff12a6c91cd23cf4789a4059068e57122186e6251228d7872e22':
        ('swaps', 'interest rate swaps', 4, 1, 1, ('interest rate swaps',)),
    '877631d8b423f32fd5df3d4ad0111356ed5260263f7f2e55507c2bdc255f9c90':
        ('default', 'interest rate', 4, 1, 1, ('interest rate',)),
    '89f8db7bb09b2f85254ec5cb0e7315a670c522aa6449172472aae0deedbf6ec4':
        ('not', 'credit', 4, 1, 1, ('credit',)),
    '8bc54a62d6b4472558eaa3b7491da129bd887ee9a1e78526c2db314137a59e33':
        ('risk', 'credit default swaps', 3, 1, 1, ('credit default swaps',)),
    '8e674cb68dac44ebdae44e01049633198bea7e7ebb64f96a15b376c4eaabd74a':
        ('and', 'interest rate', 3, 2, 2, ('interest rate',)),
    '96d556ab790ac46f281f41fca4b58946547f40c47d0237b97e5955d485aed31a':
        ('designated', 'credit default swaps', 3, 1, 1, ('credit default swaps',)),
    'af517b4033a1f5da575926e6fb2e6f00d7f959cc79e053aea7cc775580d538d6':
        ('rate', 'interest rate', 3, 2, 2, ('interest rate',)),
    'af6604ee3814f225869004f5cab0626ca5819937aab38381f03bde71918cf454':
        ('risk', 'interest rate swaps', 8, 1, 1, ('interest rate swaps',)),
    'b1460e71013d5b524cafd9e4c53d44705665bef8a0696ec7ea40df4e7913d5d1':
        ('to', 'interest rate swaps', 5, 1, 1, ('interest rate swaps',)),
    'b3a6a0040c2d5b51cce932814adc2ef43791d97a87cff6015c14670c1f38c9dd':
        ('rate', 'foreign currency', 3, 1, 1, ('foreign currency',)),
    'b5a2dcc06a45ac28158a2d9ff93b6449d750e9ec91d2224479e9a5aff75ab319':
        ('rate', 'interest rate swaps', 3, 2, 2, ('interest rate swaps',)),
    'bae59ed130b0ac3a09d1bba66231aacf482b642c9bf1cda0d7581127a06b4396':
        ('swaps', 'foreign currency', 3, 1, 1, ('foreign currency',)),
    'c4e82ac02945336f1c99bffc7718038c81022e580cf12aeee9faeec7a2a2fb45':
        ('swaps', 'interest rate', 5, 1, 1, ('interest rate',)),
    'c65d66580733d3060e065c75645174bee73a95819a134719eb9c6a7b096ef970':
        ('used', 'credit', 5, 1, 1, ('credit',)),
    'c7a2a88bce89ef5516bffc1567911fcaf2437b3cd2a6cf435d6acab55688425c':
        ('default', 'credit', 3, 2, 2, ('credit',)),
    'ce1f6558186a90fa63c84c65179571220fb815f973ef7bd2ca458b7041573752':
        ('forwards', 'foreign currency forwards', 3, 1, 1, ('foreign currency forwards',)),
    'd392fa548724caeb3f825782b072ea9e62707435260ab4c97a9d8eb7a10d523d':
        ('rate', 'currency', 4, 1, 1, ('currency',)),
    'd5cc7d882b923652fc5bf885baf50b834a701ce562ad24821207b1e4a3818fc8':
        ('and', 'foreign currency', 3, 1, 1, ('foreign currency',)),
    'd630e68fe3b78d6521d8d712f790ff393a996bf9d20d1bddc109c2719e9b8251':
        ('credit', 'interest rate swaps', 3, 1, 1, ('interest rate swaps',)),
    'd7eb7413224092344281d4d22bad66099009d8c114a2b734e18b15d11fee32e7':
        ('swaps', 'currency', 3, 1, 1, ('currency',)),
    'd8e42da2ecb9df91b488bc488fc61c6ead887da9358ef1bd9dbccfbefc319686':
        ('currency', 'interest rate', 4, 1, 1, ('interest rate',)),
    'db2a3093a124e54e6589283d92fe11632e24b4eadddce2388471b8ed44cd7a71':
        ('swaps', 'interest rate', 3, 2, 2, ('interest rate',)),
    'dcbc3e7c6b4d2d4fb371e1efc0b186ff6c8059e6fb1201b46d04e3daae47069a':
        ('swaps', 'credit default swaps', 3, 3, 2, ('credit default swaps',)),
    'e4aac4678ad7c04a31b67d0a9506e1cc456f0b416bd9bb7c9049089d7125fd9c':
        ('hedges', 'credit', 8, 1, 1, ('credit',)),
    'e9ed36f36fe60da9e3f255d431e07b092c38812abcd480cfa70df1dc98e2dee2':
        ('forwards', 'interest rate swaps', 4, 1, 1, ('interest rate swaps',)),
    'ee390882e84848403781b4f73ea83a92316080a6e82ffb3755e364e5616d4cfc':
        ('rate', 'credit', 3, 1, 1, ('credit',)),
    'eef00f5cfce4e0b4a967b27567e9cf65ee209861b4e0523e1fd452366ce3b3f9':
        ('foreign', 'interest rate swaps', 3, 1, 1, ('interest rate swaps',)),
    'f208ec46320291d0cbd027fdaad22c5da1d4e809c0f6d3e99b7f1eb8073fe2b4':
        ('and', 'credit default swaps', 3, 1, 1, ('credit default swaps',)),
    'f5d3906b2d5e92bb1ab691d2709392d422378f5b1106a300a423bf1d09672fd4':
        ('forwards', 'currency', 3, 1, 1, ('currency',)),
    'faac1277de9dda3ebc62d8b35dd62f1215dc052da9d8b13552cda146d6e702f5':
        ('risk', 'interest rate', 8, 1, 1, ('interest rate',)),
    'fc357e147f52c5e0cd3053042cf4b30657eb9f747d546f7201ca355d599e0ce8':
        ('default', 'credit default swaps', 3, 2, 2, ('credit default swaps',)),
    'fcba5a2b55ab0b6abcf836362e79f748c0adf7c18db37eadab2058879187d0d4':
        ('currency', 'foreign currency forwards', 3, 1, 1, ('foreign currency forwards',)),
    'fe4dc1e0d17671685e57a3ce8a60839694e23d88e91e9ac34cbaca6d26f3e282':
        ('default', 'interest rate swaps', 3, 1, 1, ('interest rate swaps',)),
    'ff730b65cc61e1ca1124f4b274fb9728aa26cbb5d48d587d65018aaa7f86dba6':
        ('forwards', 'interest rate', 5, 1, 1, ('interest rate',)),
}

FOLD_MID_YIELDS = [{'anchor': 'currency', 'pairs': 4, 'total': 4},
 {'anchor': 'designated', 'pairs': 2, 'total': 6},
 {'anchor': 'foreign', 'pairs': 3, 'total': 9}]
FOLD_MID_FACE = {'anchors_folded': 3,
 'anchors_resumed': 0,
 'anchors_total': 124,
 'budget': 10,
 'budget_stopped': True,
 'pairs_folded': 9,
 'round': 'r3',
 'statistics_face': 'span'}
FOLD_MID_APPEND_ORDER = [
    ('dispatch', 'currency', 4), ('frontier', '5494738fda031ae998f322f7cdb4506a1c5241802e8cb185e7b098a68f402353'), ('frontier', '6e36dbebdd7b60f9ee283e1ae76f3abd4da65da20c6c87a51dbb41defd604003'),
    ('frontier', 'd8e42da2ecb9df91b488bc488fc61c6ead887da9358ef1bd9dbccfbefc319686'), ('frontier', 'fcba5a2b55ab0b6abcf836362e79f748c0adf7c18db37eadab2058879187d0d4'), ('dispatch', 'designated', 2),
    ('frontier', '1324d942a9fec4ffbff0789d9d3a9388430c10b8e18eebf8b929cbea7a31e248'), ('frontier', '96d556ab790ac46f281f41fca4b58946547f40c47d0237b97e5955d485aed31a'), ('dispatch', 'foreign', 3),
    ('frontier', '3792d5b64f6c9b13c202783ee431965c7945d5eacbda65cba3aac3f2bdc4fdb1'), ('frontier', '6335d18b85025a64eb64108a62e5d1f649b991af73a05c1fdd6ca5dcc6d21fe4'), ('frontier', 'eef00f5cfce4e0b4a967b27567e9cf65ee209861b4e0523e1fd452366ce3b3f9'),
]
FOLD_MID_PAIR_RECORDS = {
    '1324d942a9fec4ffbff0789d9d3a9388430c10b8e18eebf8b929cbea7a31e248':
        ('designated', 'credit', 5, 1, 1, ('credit',)),
    '3792d5b64f6c9b13c202783ee431965c7945d5eacbda65cba3aac3f2bdc4fdb1':
        ('foreign', 'currency', 3, 1, 1, ('currency',)),
    '5494738fda031ae998f322f7cdb4506a1c5241802e8cb185e7b098a68f402353':
        ('currency', 'foreign currency', 3, 1, 1, ('foreign currency',)),
    '6335d18b85025a64eb64108a62e5d1f649b991af73a05c1fdd6ca5dcc6d21fe4':
        ('foreign', 'interest rate', 3, 1, 1, ('interest rate',)),
    '6e36dbebdd7b60f9ee283e1ae76f3abd4da65da20c6c87a51dbb41defd604003':
        ('currency', 'interest rate swaps', 3, 1, 1, ('interest rate swaps',)),
    '96d556ab790ac46f281f41fca4b58946547f40c47d0237b97e5955d485aed31a':
        ('designated', 'credit default swaps', 3, 1, 1, ('credit default swaps',)),
    'd8e42da2ecb9df91b488bc488fc61c6ead887da9358ef1bd9dbccfbefc319686':
        ('currency', 'interest rate', 4, 1, 1, ('interest rate',)),
    'eef00f5cfce4e0b4a967b27567e9cf65ee209861b4e0523e1fd452366ce3b3f9':
        ('foreign', 'interest rate swaps', 3, 1, 1, ('interest rate swaps',)),
    'fcba5a2b55ab0b6abcf836362e79f748c0adf7c18db37eadab2058879187d0d4':
        ('currency', 'foreign currency forwards', 3, 1, 1, ('foreign currency forwards',)),
}

FOLD_BUDGET_YIELDS = []
FOLD_BUDGET_FACE = {'anchors_folded': 0,
 'anchors_resumed': 0,
 'anchors_total': 124,
 'budget': 2,
 'budget_stopped': True,
 'pairs_folded': 0,
 'round': 'r2',
 'statistics_face': 'span'}
FOLD_BUDGET_APPEND_ORDER = [

]
FOLD_BUDGET_PAIR_RECORDS = {

}

RESUME_FIRST_YIELD = {'anchor': 'currency', 'pairs': 4, 'total': 4}
RESUME_FACE = {'anchors_folded': 15,
 'anchors_resumed': 1,
 'anchors_total': 124,
 'budget': 500,
 'budget_stopped': False,
 'pairs_folded': 64,
 'round': 'r9',
 'statistics_face': 'frame'}
RESUME_FRONTIER_IDS = [
    '0483446854273dd0ebddfb7d38ac71906709a1f4b2bc847c1fd8d3206c9cac43', '04bc1ff516e9f841142470f1d2cd3639461ad6af4a1190bcb040b0cf12acb1ba', '1324d942a9fec4ffbff0789d9d3a9388430c10b8e18eebf8b929cbea7a31e248',
    '2052c4783332ff2d9cc4f26dc0db3c73672db578f71b387e6d1e01859cb508d1', '211de9abe89ff78affc1a6d901b8f32055e894e15f4408f0e4938f014f93710f', '24ef6726fae85010dca010b64ee22d306fb11ce4b9efce98b63183ee3d0af42b',
    '295c749db4d47cdcfac7b1bd3f6e33592248be6522e8b833244fea30a9b7bb97', '29a4e04ce296300083da6b22cb0b0e601c6714f9f36236422fc362e3cf2a1c5e', '2d97bcb3e48cad2a6111b08c1d3d78917fc3e50024102c5da29bedc4f464a713',
    '2e72060b082e59f278537a47244741a0f61f4e7f1c9135e2027c718ffefe900d', '36d1dd96d5d1f4e6aa0b8e2fd2a35cdffd3d80de290c1431de501bc01937100e', '3792d5b64f6c9b13c202783ee431965c7945d5eacbda65cba3aac3f2bdc4fdb1',
    '3db468eb13ecd2a8ebf818f5135232ccc4c07c409ca1d60a434c8385136aebd2', '3dd4cf745b32b58c2bd5b231ebe8863c0e0421fd599c89b6864f70486254f10e', '495b44ac0e4aa4914c8cadc294175181867910b4f908605f7420eb34dbc70297',
    '4e9a59a9cd2f167c09a0fe579a9a4fa99545208abf856fe2e3264c24fb0ad53a', '5494738fda031ae998f322f7cdb4506a1c5241802e8cb185e7b098a68f402353', '55670cf4e63afd68f845ad20933bc68ed554cd895cb6e6a88bb1742a4dc66876',
    '5670652a1dee91988a3d22d3c223f7b455fa572e0b5efc01725f9bdcc2996c12', '580c0a17a5b954ae226795d3a2dc8f8016142a0d28c71fe639930ad9ba66f76e', '599883936f08001c51fe3081fce998849fb53bb435ead7b34efdae87615d9df7',
    '5ace09d3e143e17ce2c946f3d2f6d18383499e67329715ddcb5728a1eb85c8cd', '5c87913c635a86e84d8b6e1a68bf086022da4a2b28a572d0c240550a7f2a8c42', '5d19ab1fee74d747843b185924e860dda104cb216a1ab479495c0b9a416354a6',
    '62c9443be56173e4e2c4bb65968602096c137a740272d308f5f81dcbae707586', '6335d18b85025a64eb64108a62e5d1f649b991af73a05c1fdd6ca5dcc6d21fe4', '69f2c0f44611d476ee9f66f64ad42a5351b3467782b79f2a45a878f22876d70e',
    '6e36dbebdd7b60f9ee283e1ae76f3abd4da65da20c6c87a51dbb41defd604003', '708257c528ff0bdaa197fd7cf41b99e37847be5e02e413a86714cced9a80e2ef', '73b7cc72b058800d535baafec313bbc5916ad7e99a4af5c9b04df9a20b7e5eee',
    '7fdd976d86dbff12a6c91cd23cf4789a4059068e57122186e6251228d7872e22', '877631d8b423f32fd5df3d4ad0111356ed5260263f7f2e55507c2bdc255f9c90', '89f8db7bb09b2f85254ec5cb0e7315a670c522aa6449172472aae0deedbf6ec4',
    '8bc54a62d6b4472558eaa3b7491da129bd887ee9a1e78526c2db314137a59e33', '8e674cb68dac44ebdae44e01049633198bea7e7ebb64f96a15b376c4eaabd74a', '96d556ab790ac46f281f41fca4b58946547f40c47d0237b97e5955d485aed31a',
    'af517b4033a1f5da575926e6fb2e6f00d7f959cc79e053aea7cc775580d538d6', 'af6604ee3814f225869004f5cab0626ca5819937aab38381f03bde71918cf454', 'b1460e71013d5b524cafd9e4c53d44705665bef8a0696ec7ea40df4e7913d5d1',
    'b3a6a0040c2d5b51cce932814adc2ef43791d97a87cff6015c14670c1f38c9dd', 'b5a2dcc06a45ac28158a2d9ff93b6449d750e9ec91d2224479e9a5aff75ab319', 'bae59ed130b0ac3a09d1bba66231aacf482b642c9bf1cda0d7581127a06b4396',
    'c4e82ac02945336f1c99bffc7718038c81022e580cf12aeee9faeec7a2a2fb45', 'c65d66580733d3060e065c75645174bee73a95819a134719eb9c6a7b096ef970', 'c7a2a88bce89ef5516bffc1567911fcaf2437b3cd2a6cf435d6acab55688425c',
    'ce1f6558186a90fa63c84c65179571220fb815f973ef7bd2ca458b7041573752', 'd392fa548724caeb3f825782b072ea9e62707435260ab4c97a9d8eb7a10d523d', 'd5cc7d882b923652fc5bf885baf50b834a701ce562ad24821207b1e4a3818fc8',
    'd630e68fe3b78d6521d8d712f790ff393a996bf9d20d1bddc109c2719e9b8251', 'd7eb7413224092344281d4d22bad66099009d8c114a2b734e18b15d11fee32e7', 'd8e42da2ecb9df91b488bc488fc61c6ead887da9358ef1bd9dbccfbefc319686',
    'db2a3093a124e54e6589283d92fe11632e24b4eadddce2388471b8ed44cd7a71', 'dcbc3e7c6b4d2d4fb371e1efc0b186ff6c8059e6fb1201b46d04e3daae47069a', 'e4aac4678ad7c04a31b67d0a9506e1cc456f0b416bd9bb7c9049089d7125fd9c',
    'e9ed36f36fe60da9e3f255d431e07b092c38812abcd480cfa70df1dc98e2dee2', 'ee390882e84848403781b4f73ea83a92316080a6e82ffb3755e364e5616d4cfc', 'eef00f5cfce4e0b4a967b27567e9cf65ee209861b4e0523e1fd452366ce3b3f9',
    'f208ec46320291d0cbd027fdaad22c5da1d4e809c0f6d3e99b7f1eb8073fe2b4', 'f5d3906b2d5e92bb1ab691d2709392d422378f5b1106a300a423bf1d09672fd4', 'faac1277de9dda3ebc62d8b35dd62f1215dc052da9d8b13552cda146d6e702f5',
    'fc357e147f52c5e0cd3053042cf4b30657eb9f747d546f7201ca355d599e0ce8', 'fcba5a2b55ab0b6abcf836362e79f748c0adf7c18db37eadab2058879187d0d4', 'fe4dc1e0d17671685e57a3ce8a60839694e23d88e91e9ac34cbaca6d26f3e282',
    'ff730b65cc61e1ca1124f4b274fb9728aa26cbb5d48d587d65018aaa7f86dba6',
]
RESUME_FOLDS = [
    ('currency', 4), ('designated', 2), ('foreign', 3), ('forwards', 5),
    ('hedges', 2), ('not', 2), ('risk', 4), ('to', 4),
    ('used', 4), ('and', 7), ('credit', 2), ('default', 4),
    ('interest', 5), ('rate', 7), ('swaps', 9),
]



def _store(td):
    store = pathlib.Path(td) / "store"
    engine_main.init(store, "verifier-seat", "producer-seat")
    return store


class _Recorder:
    """A writer proxy recording every append in order while
    delegating to the real writer, in the standing fold
    tests' form."""

    def __init__(self, writer):
        self.writer = writer
        self.appends = []

    def append(self, name, node):
        self.appends.append((name, node))
        return self.writer.append(name, node)


def _run_fold(store, rows, budget, round_id):
    writer = Writer(store)
    recorder = _Recorder(writer)
    gen = pairs_mod.fold_round(recorder, store, rows, budget, round_id)
    yields = []
    face = None
    while True:
        try:
            yields.append(next(gen))
        except StopIteration as done:
            face = done.value
            break
    writer.close()
    return yields, face, recorder.appends


def _append_order(appends):
    out = []
    for name, node in appends:
        if name == "dispatch":
            out.append(("dispatch", node["anchor"], node["pairs"]))
        else:
            out.append(("frontier", node["pair_id"]))
    return out


def _pair_records(appends):
    recs = {}
    for name, node in appends:
        if name == "frontier":
            recs[node["pair_id"]] = (
                node["anchor"], node["form"], node["width"],
                node["hits"], node["spread"], tuple(node["variants"]))
    return recs


def _check_fold(store, rows, budget, round_id, yields, face, order,
                records):
    got_yields, got_face, appends = _run_fold(
        store, rows, budget, round_id)
    assert got_yields == yields
    assert got_face == face
    assert _append_order(appends) == order
    assert _pair_records(appends) == records


def test_decompose_parity_over_fixture_sentences():
    for name, sentence, node, prefixes, widths, kwargs, expected in CASES:
        form = patterns_mod.decompose(sentence, node, prefixes,
                                      widths, **kwargs)
        assert form == expected, name


def test_decompose_shared_context_reproduces_every_case():
    # One context per width vocabulary, built once and passed
    # to every call, reproduces the per-call results exactly.
    contexts = {}
    for name, sentence, node, prefixes, widths, kwargs, expected in CASES:
        key = repr(sorted(widths))
        if key not in contexts:
            contexts[key] = patterns_mod.DecomposeContext(widths)
        form = patterns_mod.decompose(
            sentence, node, prefixes, widths,
            context=contexts[key], **kwargs)
        assert form == expected, name


def test_snap_reads_the_context_sorted_widths():
    from_set = patterns_mod.DecomposeContext(WIDTHS)
    assert from_set.sorted_widths == tuple(sorted(WIDTHS))
    assert [patterns_mod._snap(gap, from_set.sorted_widths)
            for gap in range(22)] == SNAPS_FROM_SET_WIDTHS
    from_list = patterns_mod.DecomposeContext([20, 3, 10, 5])
    assert [patterns_mod._snap(gap, from_list.sorted_widths)
            for gap in range(22)] == SNAPS_FROM_LIST_WIDTHS
    empty = patterns_mod.DecomposeContext([])
    assert patterns_mod._snap(0, empty.sorted_widths) == SNAP_EMPTY_WIDTHS
    exact = patterns_mod.DecomposeContext({5})
    assert patterns_mod._snap(5, exact.sorted_widths) == SNAP_EXACT_WIDTH


def test_slot_sortings_are_the_build_time_forms():
    assert patterns_mod.SLOT_VERBS_BY_LENGTH == tuple(
        sorted(patterns_mod.SLOT_VERBS, key=len, reverse=True))
    assert patterns_mod.SLOT_MODALITIES_BY_LENGTH == tuple(
        sorted(patterns_mod.SLOT_MODALITIES, key=len, reverse=True))


def test_decompose_interleaved_width_vocabularies():
    sentence = ("we enter into one two three four velvet "
                "harbor contracts")
    got = []
    for widths in INTERLEAVED_WIDTHS:
        form = patterns_mod.decompose(sentence, NODE, set(), widths)
        got.append(None if form is None else (
            form["form_id"], tuple(form["pattern_widths"]),
            tuple(form["measured_widths"])))
    assert got == INTERLEAVED_PIN


def test_fold_round_full_round_parity():
    with tempfile.TemporaryDirectory() as td:
        _check_fold(_store(td), ROWS, 500, "r1", FOLD_FULL_YIELDS,
                    FOLD_FULL_FACE, FOLD_FULL_APPEND_ORDER,
                    FOLD_FULL_PAIR_RECORDS)


def test_fold_round_budget_stop_parity():
    with tempfile.TemporaryDirectory() as td:
        _check_fold(_store(td), ROWS, 2, "r2", FOLD_BUDGET_YIELDS,
                    FOLD_BUDGET_FACE, FOLD_BUDGET_APPEND_ORDER,
                    FOLD_BUDGET_PAIR_RECORDS)
    with tempfile.TemporaryDirectory() as td:
        _check_fold(_store(td), ROWS, 10, "r3", FOLD_MID_YIELDS,
                    FOLD_MID_FACE, FOLD_MID_APPEND_ORDER,
                    FOLD_MID_PAIR_RECORDS)


def test_fold_round_resume_parity():
    from classifier.querytree import dbread

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        writer = Writer(store)
        gen = pairs_mod.fold_round(writer, store, ROWS, 500, "r9")
        assert next(gen) == RESUME_FIRST_YIELD
        del gen
        writer.close()
        face = pairs_mod.extract_folded(store, ROWS, 500, "r9")
        assert face == RESUME_FACE
        frontier = sorted(
            e["node"]["pair_id"]
            for e in dbread.stream_entries(store, "frontier")
            if e["node"].get("kind") == "pair")
        assert frontier == RESUME_FRONTIER_IDS
        folds = [(e["node"]["anchor"], e["node"]["pairs"])
                 for e in dbread.stream_entries(store, "dispatch")
                 if e["node"].get("kind") == "pair-fold"]
        assert folds == RESUME_FOLDS


def test_fold_pending_releases_each_anchor_at_its_fold():
    # E-08: at every yield, the folded anchor's bucket is
    # already gone from pending, and no bucket is held for
    # an anchor that has not been served yet in this pass
    # structure: pending keys are exactly the anchors served
    # and not yet folded.
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        writer = Writer(store)
        gen = pairs_mod.fold_round(writer, store, ROWS, 500, "r1")
        folded = set()
        while True:
            try:
                item = next(gen)
            except StopIteration:
                break
            pending = gen.gi_frame.f_locals["pending"]
            assert item["anchor"] not in pending
            assert not (set(pending) & folded)
            folded.add(item["anchor"])
        writer.close()

