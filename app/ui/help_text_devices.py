"""The help words for the window's own screens (Devices, Settings): HELP_DEVICES,
each control's line by its key (its tooltip, with the ids of its "See also" entries in Help), and
SETTINGS_DEVICES, the "Devices" group in Help's "All settings". help_texts.py joins them with the other
screens'. Words only: nothing is imported here.
"""
# flake8: noqa

HELP_DEVICES = {'#dev-check': ['', 'q-applies'],
 '#backup': 'Loading a backup restarts AutoEQ Studio',
 '#files-folder': ['', 'q-files'],
 '#dev-rename': '',
 '#dev-eq-rename': '',
 '#dev-remove': '',
 '#prof-edit': ['', 'by-hand', 'set-use-update'],
 '#hotkey': 'Goes through its EQs, then Off; works in all apps',
 '#onoff-hotkey': ['Active device; works in all apps', 'match-loudness'],
 '#onoff-matched': ['', 'match-loudness'],
 '#profiles-matched': ['', 'match-loudness'],
 '#features': 'Shows the basic steps, all features, or your selection',
 '#features-select': 'Shows or hides each feature',
 '#features-defaults': 'Hidden features work with their default values, and your values come back when they show'}

SETTINGS_DEVICES = [{'title': 'Devices',
                     'items': [{'key': '#dev-check',
                                'title': 'Does Equalizer APO use the EQ? (Check again)',
                                'body': ['The line below the EQ of a device shows if Equalizer APO uses the EQ. It '
                                         "shows ✓ when it does. When it doesn't, the warning bar shows the cause. "
                                         'AutoEQ Studio gets this information automatically from the Benchmark tool of '
                                         'Equalizer APO. This tool only reads, and it does not change a file. AutoEQ '
                                         'Studio gets the information again each time the EQ, config.txt or the device '
                                         'changes. On a device without Equalizer APO, the warning bar at the top of '
                                         'its card says so. The line shows the other results, with no ✓.',
                                         'Check again gets the information and shows all of it in a bubble at the '
                                         'button. A click elsewhere, ✕ or Esc closes it. It shows if APO reads the '
                                         'file of AutoEQ Studio and finds the part for this device. It shows if APO '
                                         'loads the EQ that you selected for this device. It also shows the other '
                                         'lines that config.txt loads for all devices.']},
                               {'key': '#files-folder',
                                'title': 'Your files (Settings)',
                                'body': ['Your targets and measurements (Make an EQ uses them) and saved EQs '
                                         'are in one folder. Each type has a folder in it: Targets, '
                                         'Measurements, Saved EQs. The usual folder is Documents\\AutoEQ '
                                         'Studio, where Windows apps keep the files that you make. You can select a '
                                         'different folder. You can put curve files in Targets and Measurements (with '
                                         'Explorer, or with Open the folder). Make an EQ shows them in its lists.',
                                         'Change… selects a different folder. This folder must not be in the folder of '
                                         'AutoEQ Studio, because an update can delete it. With Move and start '
                                         'again, AutoEQ Studio moves your files into the new folder. If a file with the same name is in it, '
                                         'AutoEQ Studio does not replace that file. It keeps the new file in the same folder, '
                                         'with (2), (3) … after its name. Then AutoEQ Studio starts again and uses the new '
                                         'folder.',
                                         'A previous version of AutoEQ Studio kept the files in its folder (inputs, '
                                         'output). When Make an EQ opens for the first time, you can move '
                                         'them (Move them).']},
                               {'key': '#backup',
                                'title': 'Backup (Settings)',
                                'body': ['Save a backup… writes all your data in one .zip file. It has your devices, '
                                         'profiles, EQ files, settings, History, EQs to compare, targets, '
                                         'measurements and saved EQs. It does not save the curves from the '
                                         'online databases: AutoEQ Studio downloads them again when it uses them. Load '
                                         'a backup… loads the data on this PC or on a different PC. First, it saves a '
                                         'backup of the data that you have at this time. The message tells where it is. It replaces '
                                         'the files that have the same names, and it does not delete other files. Then '
                                         'AutoEQ Studio starts again.']},
                               {'key': '#hotkey',
                                'title': 'Next EQ of the active device (Settings)',
                                'body': ['This hotkey operates in all apps. It changes the EQ of the active device to '
                                         'each of its profiles in sequence, then to Off. The default hotkey is '
                                         'Ctrl+Alt+E. You can click the box and press different keys. The ✕ in the box '
                                         'removes the hotkey. Windows does not accept keys that a different app '
                                         'uses.']},
                               {'key': '#onoff-hotkey',
                                'title': 'EQ off and on, to compare (Settings)',
                                'body': ['This hotkey operates in all apps (the default hotkey is Ctrl+Alt+Space). It '
                                         'disables the EQ of the active device, to compare the sound with no EQ. Then it '
                                         'enables the EQ again. AutoEQ Studio does not save this condition. If you '
                                         'select an EQ for the device, or start AutoEQ Studio again, the EQ is on '
                                         'again. If the device has no EQ on, the hotkey enables the last EQ of the '
                                         'device.',
                                         'The tray icon menu also has this item (EQ off, to compare). When the EQ of a '
                                         'device is off, a bar at the top of the window shows it. The bar has Enable '
                                         'it again. This bar is the same as the bar of Use for 5 minutes on.']},
                               {'key': '#onoff-matched',
                                'title': 'Match loudness when EQ is off (the on/off hotkey)',
                                'body': ['On (the default setting): “off” is no EQ, at a lower volume. It has the same '
                                         'loudness as the EQ (pink noise as the ear hears it, as in Listen). So, you '
                                         'compare the sound, not the volume. A sound with more loudness is almost '
                                         'always better to the ear. The notification shows the difference. An EQ with '
                                         'no pre-amp can have more loudness than no EQ. Then the same level is not '
                                         'possible without clipping, and the notification shows this. Off: “off” is no '
                                         'EQ, with no other change.']},
                               {'key': '#features',
                                'title': 'Features',
                                'body': ['Selects how much of the app shows. Simple shows the usual steps: select '
                                         'the files, calculate, save or use the EQ, and listen. Advanced shows all '
                                         'the features. Custom shows the features that you selected.',
                                         'At the start, a hidden feature works with its default values. For '
                                         'example, a target has no adjustments. Your values come back when the '
                                         'feature shows again. A tick box in the window of “Select features…” '
                                         'changes this.']},
                               {'key': '#features-defaults',
                                'title': 'Hidden features use their default values',
                                'body': ['Ticked: a feature that you hide works with its default values. For '
                                         'example, a target has no adjustments while Adjust… does not show. Your '
                                         'values come back when you show the feature again, or clear this box.',
                                         'Not ticked: a feature that you hide keeps its values. They stay in use, '
                                         'and you change them when the feature shows.',
                                         'The box is for Simple and for Custom. At the start it is ticked. '
                                         'With Advanced you cannot change it: Advanced hides no feature.']},
                               {'key': '#features-select',
                                'title': 'Select features…',
                                'body': ['Opens a window with a tick box for each feature, in the parts of the '
                                         'app. With Custom, a tick shows or hides the feature immediately. With '
                                         'Simple or Advanced, the window shows the features of that selection, and '
                                         'you cannot change them. The window has the Features list too: select '
                                         'Custom there to tick your own, or another selection to see what it '
                                         'shows.']},
                               {'key': '#profiles-matched',
                                'title': "Match loudness of a device's profiles",
                                'body': ['On: all the profiles of a device have the same loudness. The app decreases '
                                         'the volume of each profile to the loudness of the profile with the least '
                                         'loudness (pink noise as the ear hears it, as in Listen). So, when you go '
                                         'from one profile to the next, you compare the sound, not the volume. The '
                                         'files of the profiles do not change. The app never increases the volume, so '
                                         'this cannot cause clipping.',
                                         'One profile with a large negative pre-amp decreases the volume of all the '
                                         'profiles of that device. A device with one profile does not change. Off '
                                         '(the default setting): each profile has its own loudness.']},
                               {'key': '#prof-edit',
                                'title': 'Edit in Make an EQ (Profiles)',
                                'body': ['Edit in Make an EQ opens the selected profile in Make an EQ as a manual EQ. You '
                                         'can change its filters in the table, in the sliders or on the graph, and '
                                         'listen to it. A device that has this profile on plays each change while you '
                                         'edit, and Undo changes puts back the EQ from before. But some conditions can '
                                         'prevent this (refer to “Update a profile (Use on device)”). If no device has '
                                         'the profile on, Use on device › Update “its name” saves the changes in the '
                                         'profile. The profile keeps its name and its devices.',
                                         'Make an EQ cannot edit some profiles (a graphic EQ, or other filter types). '
                                         'For these, you can use the EQ as a new profile. Use on device can also put a '
                                         'result into a profile that you have (Update a profile). The profile keeps '
                                         'its name and its devices.']},
                               {'key': '#dev-rename',
                                'title': 'Rename… (a device)',
                                'body': ['Your name for a device (for example, “Dongle – KZ”). AutoEQ Studio shows it '
                                         'in the list, the tray and the notifications. The Windows name stays below it. '
                                         'If the name is empty, the device has the Windows name again.']},
                               {'key': '#dev-eq-rename',
                                'title': 'Rename… (a profile of a device)',
                                'body': ['The button before the ✕ in the row of a profile gives the profile a '
                                         'different name. It is the same as Rename… in Profiles: the profile has the '
                                         'new name on all devices, and its files get that name too.']},
                               {'key': '#dev-remove',
                                'title': 'Remove (a device)',
                                'body': ['Remove removes the selected device from Devices. You can remove a device '
                                         'only when it is not connected. This is a device that the Windows list does '
                                         'not have, or shows as not connected.',
                                         'After an update of Equalizer APO or of Windows, the Windows list can show a '
                                         'device again. It can have a different name. Then Devices shows the device '
                                         'two times, and you can remove the one that is not connected.',
                                         'The profiles of the device stay in Profiles and on the other devices. If the '
                                         'device is in the Windows list, AutoEQ Studio does not show it until you '
                                         'connect it again. Then it shows as a new device, with no profiles and with '
                                         'its EQ off.',
                                         'The message has Undo for 20 seconds. After Undo, the device has its '
                                         'profiles, its EQ and your name for it again.']},
                               {'key': '#use-device',
                                'title': 'Use on device (Make an EQ)',
                                'body': ['Use on device is a button of the result in Make an EQ. Its menu has 3 types '
                                         'of rows:',
                                         ['A row with the name of a device makes the EQ a new profile of that device, '
                                          'and the profile is on. The devices that are not connected are in Other '
                                          'devices.',
                                          'Update a profile puts the EQ into a profile that you have (refer to '
                                          '“Update a profile (Use on device)”).',
                                          'Use for 5 minutes on uses the EQ on a device for 5 minutes (refer to “Use '
                                          'for 5 minutes on (Use on device)”).'],
                                         'The menu cuts a long name in its middle (“…”). The tooltip of the row shows '
                                         'all of the name.']},
                               {'key': '#use-try',
                                'title': 'Use for 5 minutes on (Use on device)',
                                'body': ['With this menu item, the device uses the EQ in all apps for 5 minutes. '
                                         'AutoEQ Studio does not make a profile of it. A bar at the top (and the tray '
                                         'icon menu) shows the remaining time. The bar has Keep it (the EQ becomes a '
                                         'profile, and it is on) and Don\'t keep it. After the 5 minutes, or if AutoEQ '
                                         'Studio stops, the device has its EQ again.']},
                               {'key': '#use-update',
                                'title': 'Update a profile (Use on device)',
                                'body': ['In the menu of Use on device, Update a profile shows all your profiles. The '
                                         'profiles that a device has on are first. A row puts the EQ of the result '
                                         'into that profile. The row shows the '
                                         'first device that has the profile on, and the number of other devices. Its '
                                         'tooltip shows all of them. The message after the update shows each group of '
                                         'devices with a maximum of 3 names, and the number of other devices.',
                                         'The profile keeps its name, its file name, and its devices. A device that '
                                         'has the profile only in its list does not change. The conditions that follow '
                                         'tell when a device that has the profile on uses the new EQ:',
                                         ['If Equalizer APO does not use AutoEQ Studio, no device uses the new EQ '
                                          'immediately. The devices use it after you click Add AutoEQ Studio to APO… '
                                          'on the Devices screen.',
                                          'While a device uses an EQ for 5 minutes, it does not change. If you click '
                                          'Keep it, the EQ for 5 minutes becomes a new profile of the device, and this '
                                          'profile is on. If you do not click Keep it, the device uses the new EQ '
                                          'when the EQ for 5 minutes stops.',
                                          'While a device has its EQ off to compare, it does not change. When its EQ '
                                          'is on again, the device uses the new EQ.',
                                          'A device that is not connected uses the new EQ when you connect it.',
                                          'A device on which Equalizer APO is not installed does not use the EQ (refer '
                                          'to Devices).',
                                          'In all other conditions, a connected device uses the new EQ immediately.'],
                                         'You can update a profile from a different result. Then the From column of '
                                         'Profiles shows the file name of that result.',
                                         'When you click the row, the app updates the profile immediately. The message '
                                         'has Undo for 20 seconds (Ctrl+Z does the same). After Undo, the profile has '
                                         'its previous EQ again. Undo is not possible after you delete the profile, or '
                                         'after its file changes again.',
                                         'The result can come from a profile (Edit in Make an EQ). Then Update “its '
                                         'name” is the first row of the menu. Make an EQ cannot show some items, such '
                                         'as a graphic EQ or other filter types. If the file of that profile has them, '
                                         'the row is off. For that profile, you can use the EQ as a new profile.']}]}]
