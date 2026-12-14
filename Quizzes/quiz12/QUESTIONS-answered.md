# CSCI 4061 -- Quiz 12 (answered)

> Archived from the Canvas quiz page
> <https://canvas.umn.edu/courses/579183/quizzes/1261372>
>
> | | |
> |---|---|
> | **Due** | Mon Dec 14, 2026 11:59pm |
> | **Points** | 10 (10 questions, 1 pt each) |
> | **Available** | Dec 7, 2026 12:00am - Dec 14, 2026 11:59pm |
> | **Allowed attempts** | 10 |
> | **Time limit** | none |

> **Note:** Answered copy of `QUESTIONS.md`; every choice cites the Week 13 slides, Lec22 *Replication* (Dec 1) and Lec23 *Replication/Partitioning* (Dec 3). No question touches Lab 13 (two-phase commit, Dec 7). Q5 and Q8-Q10 were also checked with a small Python program in the devcontainer. Two answers are judgment calls, each with a fallback named in its note: Q4 and Q10.

---

## Quiz Instructions

This quiz focuses on course content introduced in the lectures of Week 13, the reading assignments associated with these lectures, and Lab 13. To prepare for this quiz, make sure you are familiar with these materials, and review them as necessary.

Credit is earned for this quiz when you submit your answers. You may submit up to ten times before the quiz deadline (usually one week after the quiz's release date).

## Questions

### Question 1

In which of the following scenarios would a single-leader replication strategy be most appropriate?

- [ ] A workload that has far more write requests than read requests
- [X] A workload that has far more read requests than write requests
- [ ] A workload that has a roughly equal number of write and read requests
- [ ] None of the above

> **Why:** Lec22 slide 15: "For Reads: Just add more followers to the system", which is "Acceptable if workload is dominated by read requests", but "For Writes: Not much you can do. Single leader is bottleneck", since "All write requests still must go through the leader node". The write-heavy case goes to leaderless replication instead (slide 32: "Your system's workload is dominated by writes rather than reads").

### Question 2

Which of the following is an advantage of synchronously applying updates to all replicas in a single-leader system?

- [ ] It minimizes the latency experienced by the end user
- [ ] It allows updates to be handled in the background
- [X] It keeps all replicas tightly synchronized regarding the system's state
- [ ] It scales well to systems containing many nodes

> **Why:** Lec22 slide 14, Synchronous column: "+ Leader and followers always stay synchronized". The other three are in the Asynchronous column: "+ More efficient, no blocking", "+ Can run in background", "+ Accommodates large scale (many nodes)". Synchronous is the opposite on each: "- Expensive and Slow" and "- Impractical for a large system with many followers", because the "Leader waits for all followers to reply before reporting success to the client" (slide 13).

### Question 3

Which of the following consistency models stipulates that the user will never read *older* data after already reading more recent data in a previous request?

- [ ] Strong Consistency
- [X] Monotonic Consistency
- [ ] Read-After-Write Consistency
- [ ] Eventual Consistency

> **Why:** Lec22 slide 23: "Monotonic Consistency: A sequence of reads of the same data always returns same or newer version". It fixes "User sees the system go "back in time" by reading from replicas with increasing lag": slide 22 reads 72 seats from a follower 3 minutes behind, then 114 from one 30 minutes behind. Read-after-write is only about your own writes (slide 21: "A client should always see their own writes reflected in future reads"). Eventual consistency only promises convergence "If no writes occur" (slide 19). Strong consistency asks for more: "Every read reflects the system's most recent write" (slide 24).

### Question 4

Which of the following is *not* an advantage of multi-leader replication over single-leader replication?

- [ ] The system can more easily scale up in response to a higher volume of write requests
- [X] The system can more easily scale up in response to a higher volume of read requests
- [ ] System functionality and performance is less dramatically impacted by the failure of a leader node
- [ ] Leaders can now be geographically distributed to reduce response times perceived by users

> **Why:** Lec22 slide 26 gives two reasons to "go beyond single-leader replication": "Avoid leader as a single point of failure: System can keep operating if one leader fails" (choice 3) and "More easily accommodate geo-distributed users: Each communicates with the closest leader for write requests" (choice 4). Reads gain nothing: single-leader already scales them ("Just add more followers to the system", slide 15). Writes are where single-leader is stuck ("Single leader is bottleneck", slide 15), and more leaders means more nodes that accept writes. Judgment call: slide 26 doesn't list write scaling either, so choice 1 is inferred from slide 15, not quoted. If Canvas marks this wrong, try choice 1.

### Question 5

Which of the following is *not* a valid configuration for quorum consistency?

- [ ] n = 5, r = 3, w = 3
- [ ] n = 5, r = 1, w = 5
- [ ] n = 5, r = 3, w = 5
- [X] n = 5, r = 4, w = 1

> **Why:** Lec22 slide 33 (Lec23 slide 5): "This works as long as: r + w > n". Here 4 + 1 = 5, which is not greater than 5; the others give 6, 6 and 8. The rule exists so that "Any read request will contact at least one node that has seen any particular write request" (slide 34). Choice 2 is slide 35's "Fast Reads, Slow Writes: r = 1, w = n". Checked by trying every read set against every write set for n = 5: the first three always share a node, but with r = 4, w = 1 a read of nodes 0-3 misses a write that only reached node 4.

### Question 6

Which of the following is the most effective method for dealing with write conflicts?

- [ ] Arbitrarily choose one of the writes to accept, and reject the other
- [ ] Merge the outcomes of the two writes together into one result
- [ ] Record the problem and alert a human that it should resolve the conflict
- [X] Trick Question: It depends on the application

> **Why:** The slides list the first three as options and never rank them. Lec22 slide 30, "Potential Solutions": "Force Convergence: Break tie between concurrent writes, e.g., by user ID, request ID, leader ID" (choice 1) and "Record problem and pass it on to user (e.g., git merge conflicts)" (choice 3). Lec23 slide 10 repeats the menu for a version mismatch: "Report an error", "Merge versions if possible (depends on application)", "Record both versions and get a human to fix things".

### Question 7

Which of the following is an advantage of range-based data partitioning?

- [ ] It ensures that load is evenly distributed across the partitions
- [X] It enables efficient processing of sequential data values
- [ ] It ensures that especially popular data values are not concentrated on one partition
- [ ] It ensures that especially unpopular data values are not concentrated on one partition

> **Why:** Lec23 slide 25: "Each node is responsible for some contiguous range of values" (origin airports AAA-CDG on one node, CDH-HNL on the next), so neighbouring keys sit together and a scan over a range touches few nodes. The slides don't state this advantage in words; DDIA ch. 6, "Partitioning by Key Range", does (range scans are easy; cited from memory, not re-checked against the book). The other three are what range-based is bad at: "Trying to keep range-based partitioning fair is hard: Must attempt to forecast future demand for each data value" (slide 26). Mixing popular and unpopular items is the goal of the hash-based alternative: "Hopefully, each partition gets mix of both popular and unpopular items" (slide 26).

### Question 8

Which of the following partitioning schemes will minimize the work involved in repartitioning data when nodes are added to or removed from a system?

- [ ] Range-Based Partitioning
- [ ] Hash-Based Partitioning
- [X] Consistent Hashing
- [ ] Potato Hashing

> **Why:** Lec23 slide 30 sets the "Goal: Add/remove nodes with minimal data movement", and consistent hashing meets it: slides 34-37 each say "Important: Only one node is affected by the change" and "Hopefully only a few values in a large system with many nodes". Plain hash-based partitioning (`Partition = Hash(Item) % n`, slide 28) is the bad case: "This means we have to re-assign all data items to new nodes" (slide 29, whose table puts 231 in partition 1, 0, 3, 1 for n = 2, 3, 4, 5). The slides don't cover rebalancing range-based partitions. Checked: going from 5 to 6 nodes, `hash % n` moved 83.4% of 100,000 keys; consistent hashing moved 16.0% on average over 200 random rings, always from a single node.

### Question 9

When a node with ID *x* is removed from a system using consistent hashing, which other nodes have to assume responsibility for its data values?

- [ ] Many other nodes, it depends on the size of the system's total data set
- [ ] Many other nodes, it depends on the total number of nodes at the time of the removal
- [ ] One other node: the node with the largest ID less than *x*, wrapping around `0` if needed
- [X] One other node: the node with the smallest ID greater than *x*, wrapping around `0` if needed

> **Why:** Lec23 slide 35: "If node leaves, transfer values to following node in ring" and "Important: Only one node is affected by the change". In the figure, node 25 (hashes 20-25) leaves and node 29 becomes "29: 20-29". "Following" is the next higher ID: slide 32 stores a value "at node with smallest ID that exceeds hash(k)", and with *x* gone that is the smallest ID above *x*. Node "2: 30-2" shows the wrap around `0`. Checked: on slide 33's ring, removing 25 sent hashes 20-25 to node 29; over 20,000 random rings the one receiver was always the smallest ID greater than *x*.

### Question 10

When a node with ID *x* is added to a system using consistent hashing, which other nodes transfer some of their data values to node *x*?

- [ ] Many other nodes, it depends on the size of the system's total data set
- [ ] Many other nodes, it depends on the total number of nodes at the time of the addition
- [ ] One other node: the node with the largest ID less than *x*, wrapping around `0` if needed
- [X] One other node: the node with the smallest ID greater than *x*, wrapping around `0` if needed

> **Why:** Lec23 slide 37's figure: node 15 joins and takes hashes 10-15 from node 19, whose label changes from "19: 10-19" to "19: 16-19"; no other node changes ("Important: Only one node is affected by the change"). 19 is the smallest ID greater than 15. Slide 32's rule gives the same: before *x* joins, the hashes just below *x* are stored at the next ID above *x*. Judgment call: the slide's text says "take ownership of data values from previous node in ring", but its arrows run 9 -> 15 -> 19, so the donor 19 comes *after* 15, the same side as in Question 9. This copy follows the figure and the rule. If Canvas marks it wrong, the quiz was keyed to the slide's wording; try choice 3. Checked: on slide 33's ring, adding 15 took hashes 10-15 from node 19; over 20,000 random rings the one donor was always the smallest ID greater than *x*, never the largest ID less than *x*.
