# CSCI 4061 -- Quiz 12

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

---

## Quiz Instructions

This quiz focuses on course content introduced in the lectures of Week 13, the reading assignments associated with these lectures, and Lab 13. To prepare for this quiz, make sure you are familiar with these materials, and review them as necessary.

Credit is earned for this quiz when you submit your answers. You may submit up to ten times before the quiz deadline (usually one week after the quiz's release date).

## Questions

### Question 1

In which of the following scenarios would a single-leader replication strategy be most appropriate?

- [ ] A workload that has far more write requests than read requests
- [ ] A workload that has far more read requests than write requests
- [ ] A workload that has a roughly equal number of write and read requests
- [ ] None of the above

### Question 2

Which of the following is an advantage of synchronously applying updates to all replicas in a single-leader system?

- [ ] It minimizes the latency experienced by the end user
- [ ] It allows updates to be handled in the background
- [ ] It keeps all replicas tightly synchronized regarding the system's state
- [ ] It scales well to systems containing many nodes

### Question 3

Which of the following consistency models stipulates that the user will never read *older* data after already reading more recent data in a previous request?

- [ ] Strong Consistency
- [ ] Monotonic Consistency
- [ ] Read-After-Write Consistency
- [ ] Eventual Consistency

### Question 4

Which of the following is *not* an advantage of multi-leader replication over single-leader replication?

- [ ] The system can more easily scale up in response to a higher volume of write requests
- [ ] The system can more easily scale up in response to a higher volume of read requests
- [ ] System functionality and performance is less dramatically impacted by the failure of a leader node
- [ ] Leaders can now be geographically distributed to reduce response times perceived by users

### Question 5

Which of the following is *not* a valid configuration for quorum consistency?

- [ ] n = 5, r = 3, w = 3
- [ ] n = 5, r = 1, w = 5
- [ ] n = 5, r = 3, w = 5
- [ ] n = 5, r = 4, w = 1

### Question 6

Which of the following is the most effective method for dealing with write conflicts?

- [ ] Arbitrarily choose one of the writes to accept, and reject the other
- [ ] Merge the outcomes of the two writes together into one result
- [ ] Record the problem and alert a human that it should resolve the conflict
- [ ] Trick Question: It depends on the application

### Question 7

Which of the following is an advantage of range-based data partitioning?

- [ ] It ensures that load is evenly distributed across the partitions
- [ ] It enables efficient processing of sequential data values
- [ ] It ensures that especially popular data values are not concentrated on one partition
- [ ] It ensures that especially unpopular data values are not concentrated on one partition

### Question 8

Which of the following partitioning schemes will minimize the work involved in repartitioning data when nodes are added to or removed from a system?

- [ ] Range-Based Partitioning
- [ ] Hash-Based Partitioning
- [ ] Consistent Hashing
- [ ] Potato Hashing

### Question 9

When a node with ID *x* is removed from a system using consistent hashing, which other nodes have to assume responsibility for its data values?

- [ ] Many other nodes, it depends on the size of the system's total data set
- [ ] Many other nodes, it depends on the total number of nodes at the time of the removal
- [ ] One other node: the node with the largest ID less than *x*, wrapping around `0` if needed
- [ ] One other node: the node with the smallest ID greater than *x*, wrapping around `0` if needed

### Question 10

When a node with ID *x* is added to a system using consistent hashing, which other nodes transfer some of their data values to node *x*?

- [ ] Many other nodes, it depends on the size of the system's total data set
- [ ] Many other nodes, it depends on the total number of nodes at the time of the addition
- [ ] One other node: the node with the largest ID less than *x*, wrapping around `0` if needed
- [ ] One other node: the node with the smallest ID greater than *x*, wrapping around `0` if needed
