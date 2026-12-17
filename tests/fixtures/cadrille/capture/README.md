# Cadrille capture controls

The recording fake decoder answers the locked stream protocol with
synthetic replies. The capture tests supply the committed CAD-Recode
reference and C2 evidence for two stems. The fake reads and checks each
durable reservation before returning anything. Its log records the
received cloud hash, checkpoint and stem.

The terminal outcomes cover an empty reply, a reply stopped at the
token ceiling, arbitrary UTF-8, invalid reply framing and a decoder
that exits during a request. The interruption case leaves the fake
blocked with a benign child in its process group, checks that both
processes exit when the outer command receives a signal and verifies
that resume preserves the spent reservation.
