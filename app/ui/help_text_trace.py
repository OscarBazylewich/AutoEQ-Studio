"""The help words for Trace a graph image (the tracer): HELP_TRACE, each control's line by its key (the #tr-* keys:
its tooltip, with the ids of its "See also" entries in Help), and SETTINGS_TRACE, the "Trace a graph image" group in
Help's All settings. help_texts.py joins them with the other screens'. Words only: nothing is imported here.
"""
# flake8: noqa

HELP_TRACE = {'#tr-auto-on': ['', 'automatic-settings'],
 '#tr-d1': '',
 '#tr-d2': '',
 '#tr-f1': '',
 '#tr-f2': '',
 '#tr-snap': '',
 '#tr-every': 'For axes with uneven spacing',
 '#tr-tol': 'Higher = matches noisier or softer curve edges',
 '#tr-ppo': '',
 '#tr-fmin': '',
 '#tr-name': '',
 '#tr-dashed': '',
 '#tr-shows': ['', 'compensated'],
 '#tr-comp': ['Reference target for a relative graph; added back to the traced curve', 'compensated'],
 '#tr-target-line': ['', 'tracer',
                     'databases']}

SETTINGS_TRACE = [{'title': 'Trace a graph image',
                   'items': [{'key': '#tr-auto-on',
                              'title': 'Default values (tracer)',
                              'body': ["The app sets the default values of the tracer's settings for the image. "
                                       'These are color tolerance, points per octave, the range to save and dashed '
                                       'lines. If you change a setting, it shows “custom”. The app keeps your value '
                                       'until you click ↺ or open a new image. “Revert to defaults” makes all your '
                                       'values default again.',
                                       'The app always works carefully. It makes the labels larger before it reads them, '
                                       'and tries again if necessary. It puts the traced line between pixels. A traced '
                                       'line can stop before the end of the curve. Then it tries again as a dashed '
                                       'line and with more color tolerance. (Before version 1.0.13, a slider set the '
                                       'speed and the precision. With each setting, the time was about 1 s, and the '
                                       'fast setting did not find dashed lines.)']},
                             {'key': '#tr-d1',
                              'title': 'Top red line (dB)',
                              'body': ['The dB label of the grid line at the top red line. You can use two grid lines '
                                       'with labels, if they are far from each other.']},
                             {'key': '#tr-d2',
                              'title': 'Bottom red line (dB)',
                              'body': ['The dB label of the grid line at the bottom red line.']},
                             {'key': '#tr-f1',
                              'title': 'Left blue line (Hz)',
                              'body': ['The frequency of the grid line at the left blue line. If the app reads it from '
                                       'the image, the app writes it here. Check it.']},
                             {'key': '#tr-f2',
                              'title': 'Right blue line (Hz)',
                              'body': ['The frequency of the grid line at the right blue line.']},
                             {'key': '#tr-snap',
                              'title': 'Align with grid lines',
                              'body': ['The lines that you drag move to the nearest grid line, and stay on it.']},
                             {'key': '#tr-every',
                              'title': 'Follow all grid lines',
                              'body': ['The app uses all the grid lines between the blue lines, for graphs with '
                                       'irregular axes. For other graphs, it causes no problems.']},
                             {'key': '#tr-tol',
                              'title': 'Color tolerance',
                              'body': ["How different a pixel's color can be from the curve's color, and be part of the "
                                       'curve. For curves with a weak color or edges that are not sharp, increase it. If '
                                       'the traced line goes to a different line, decrease it. Trace '
                                       'automatically and Click curve use this value.']},
                             {'key': '#tr-ppo',
                              'title': 'Points per octave',
                              'body': ['The number of points per octave that the app saves. squig.link uses 48. '
                                       'More points only make the file larger.']},
                             {'key': '#tr-fmin',
                              'title': 'Save from … to (Hz)',
                              'body': ['The frequency range to save (from … to), in the range that you traced. Automatic: '
                                       "the range of the graph's axis."]},
                             {'key': '#tr-name',
                              'title': 'Name',
                              'body': ["The saved file's name. If there is more than one curve, the app adds the label of "
                                       'each curve to its file name. The labels can be L and R, for example.',
                                       'For an image from a website, the file has the name of the entry. With more '
                                       'than one measurement curve, each file also has the name of its curve.']},
                             {'key': '#tr-dashed',
                              'title': 'Dashed or dotted line',
                              'body': ['For dashed or dotted curves: the traced line continues across the spaces. '
                                       'Trace automatically and Click curve use this setting.']},
                             {'key': '#tr-shows',
                              'title': 'The graph shows',
                              'body': ['The type of the graph in the image. The name of the add button and the gray '
                                       'text below it change with your selection.',
                                       ['A measurement: the image shows the frequency response of an IEM or '
                                        'headphone. Add as measurement saves the curve and does not change it.',
                                        'A measurement as the difference from a target: the image shows the '
                                        'difference of an IEM or headphone from a target (a compensated graph). '
                                        'Select that target in “Target of the graph”. Add as measurement adds the '
                                        'target to the curve and saves the result.',
                                        'A target line: the image shows a target. Add as target saves the selected '
                                        'curve as a target and does not change it.',
                                        'A target line as the difference from a target: the image shows the '
                                        'difference of a target from a different target (a compensated graph). Select '
                                        'the different target in “Target of the graph”. Add as target adds it to the '
                                        'selected curve and saves the result as a target.'],
                                       'For an image from a website, the app makes the selection. For an entry of a '
                                       'target or from Find a target, it selects “A target line”. For an image with '
                                       'only a target line, it also selects “A target line”. For other entries, it '
                                       'selects “A measurement”. You can change the selection.']},
                             {'key': '#tr-comp',
                              'title': 'Target of the graph',
                              'body': ['This list shows only for two choices. One is “A measurement as the difference '
                                       'from a target”. The other is “A target line as the difference from a target”. '
                                       'Select the target that the graph shows the difference from. The app adds the '
                                       'target to the curve when you save it. The target must be in the app.']},
                             {'key': '#tr-target-line',
                              'title': 'Add the target line as target…',
                              'body': ["Save the graph's target line as a new target. You give its name first. It "
                                       'shows only when the app found a target line next to a measurement in a '
                                       'website image.',
                                       'If the image has only a target line, the app traces that line as the curve. It '
                                       'also selects “A target line” in “The graph shows”. So, the add button is Add '
                                       'as target. If you select “A measurement”, Add as measurement also adds the '
                                       'line. If the image has more than one target line, show only one target on '
                                       'the graph of the website, then capture the graph again.',
                                       'Add as measurement does not add the target line. If you change the target '
                                       'line, it becomes a measurement curve. For example, you erase a part of it or '
                                       'rename it. To add it as a target, select it. Select “A target line” in “The '
                                       'graph shows”. Then click Add as target. To remove it from the measurement, '
                                       'click its ✕ (Remove curve) on 2 Trace.']}]}]
