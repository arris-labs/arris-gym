# Cadrille replay controls

`paired-iou.json` supplies four aligned stems and their IoUs from the
mesh and Gym grades and their Chamfer outcomes. Each checkpoint has a
denominator of four. The
SFT zero-filled IoU means are 0.5 and 0.25, and the RL means are both
0.25. Stem 0 retains two successful IoUs. Stem 1 gains a joint success
because both RL IoUs are observed zeros. No stem loses a shared success.
Each checkpoint has one observed Chamfer distance and three absent
distances.

`disjoint-box.py` builds an axis-aligned cube at 1,000 to 1,010 on each
generated coordinate axis. Its minimum metric coordinate is 5.5 under
ADR-0058, while the verified reference fits in the unit cube. Both
intersection volumes are zero. The test freezes the cube's triangulated
faces by construction and runs the program in the Gym worker.

The replay test also uses the [displaced box](../frames/displaced-box/)
on stem 0 of the pinned CAD-Recode validation reference. Stem 0 is
rejected by the target reader. The box still executes and aligns in Gym.
The other two checkpoint records carry syntax and empty-output outcomes.
The tests check these records and corruptions of unselected inputs through
the replay command.
[Replay tests](../../../test_cadrille_replay.py) ·
[ADR-0058](../../../../docs/adr/0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md)
