Three worked examples
=====================

Run these commands from worked_example/ with Python 3.9 or later:

    python reproduce.py
    python replay_figure4.py
    python compare_publications.py

Each script checks its result against the expected JSON before printing it. The archived outputs are output.json, figure4_output.json and publication_output.json, in command order.

A missing comparison in Figure S1
---------------------------------
figure_s1.json defines a graph with a verified boundary R0 and known edges. Each edge leads from an input to a record that consumed it. A node has value 0 for agreement, 1 for discrepancy or null for a missing comparison. Only C2 has a missing value.

reproduce.py checks each discrepant node's strict ancestors, then tries both values of C2 and reports the intersection and union of the resulting first-divergence sets. The unresolved path starts at the last verified boundary, C1. C2 and C4 are the candidate locations. C3 agrees locally, but its ancestry contains C2. The path printer follows this fixture's single unresolved branch. Section 3.4 of the paper gives the general traversal.

Replaying a one-bit encoder
---------------------------
The numerical Figure 4 in the paper uses H000, transmission 17, phase 1. The files named figure4_* here are a separate example with retained phase z=0 and nominal publication v=0. The encoder computes y = v XOR z XOR b. For z=0 the reference mapping (b=0) passes v through; the altered mapping (b=1) complements it.

S3 flips the publication, S4 flips the mapping, and S5 flips both. If the changes cancel there is no captured mismatch to trigger replay. S3-gap uses the S3 capture with its phase record hidden and no independent reset record. Replay then lacks a required input. figure4_cases.json gives the inputs and figure4_expected.json the expected decisions. A null replay output means the replay did not run.

Repeated transmission of one publication
----------------------------------------
publication_cases.json contains two reference publications, p17=0 and p18=1. In the complete fixture, both captured occurrences n and n+1 read p17. The positional rule assigns p17 then p18. The linked rule follows the recorded source. With the link hidden, both sources remain feasible. Choosing a source by matching the payload would hide a flipped bit in this example.

The three cases retain the repeated send, hide its identifier or flip its payload. The oracle reads the original source in all three. publication_expected.json gives the expected results for the two occurrences. The test window sets no deadline for transmitting p18. All three fixtures use symbolic fields.
