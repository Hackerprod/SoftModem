# Live isolated bench

Astra A / Sol B. Preregistered sequence: ok, ok, ok, silent, wrong.
Three consecutive complete positive resets required. Two independent
negative resets must both refuse acknowledgement. Count all attempts.

Use only the synthetic subscriber of the existing 001/01 fixture in RAM.
QEMU snapshot, restrict=on, SSH host forwarding only 127.0.0.1:2222.
No radio. Verify temporary app at 115200 before opening the bridge.
No NAS frames, key material, subscriber identifiers or raw traffic in reports.

For each reset: require READY, pre-attach DATA blocked, live NAS responses
from the board, ATTACHED with valid assigned address and bearer, GTP tunnel,
board UDP query, server receipt and response via ogstun and GTP-U, board
confirmation of both fresh nonces at the server, detach, release and
post-detach DATA blocked. For silent omit server and report absence to
the board. For wrong change the returned query nonce on the server.
Check tuple, lengths, checksums, GTP source and TEID. Keep transport
state and aggregate result fields only. The peer is local to the VM.
No claim about LTE radio, operator acceptance or public IP connectivity.
