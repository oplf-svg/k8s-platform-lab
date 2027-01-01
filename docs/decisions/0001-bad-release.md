# 0001: What a bad release is

24 November 2026. The numbers were proposed by Claude, and the owner of this repo chose to use them. Three were added by Claude
afterwards and are marked: the limit for slow answers, because a rule without it would let a slow release through; the early
look, because without it the 150 errors below could not be kept; and what nobody answered, because a pod that dies would
otherwise not count.

A release is bad when **one** of these is true. Everything is measured at the front, and for the new release alone.

| | Bad when | Why |
|---|---|---|
| Wrong answers | More than 2% of at least 300 requests, after 75 seconds | See the table below |
| Slow answers (added) | More than 2% of the same requests take longer than 1 second | The stand-in answers at once when it is well, so 1 second is far away from good |
| Clearly bad (added) | More than 10% of at least 50 requests are wrong, or slow. Looked at every 5 seconds | What is clearly bad should not be shown to people for 75 seconds |
| Unanswered (added) | In the last 30 seconds more than 1% of all requests, if there were 250, got no answer from any pod | Nobody can say which release it was. In doubt the new one goes back |
| Not ready | After 120 seconds | The default of Argo Rollouts is 600 seconds, and then it only says that it is late |
| Nothing measured | Fewer than 300 requests after 75 seconds, or no answer from Prometheus | No numbers are not good numbers |

And this is acceptable when a release is bad:

| | At most | Why |
|---|---|---|
| Errors that clients saw | 150, at 50 requests a second | See the table below |
| Until it is rolled back | 120 seconds after its first answer | 75 seconds for the long look, and the rest to read, decide and remove the pods |

**Why 75 seconds and not 60.** In 60 seconds the one new pod gets 300 requests on average, so every second time it would be
fewer. In 75 seconds it is 375, and fewer than 300 is four standard deviations away.

## What it catches, and what people see until then

Calculated with 4,000 made-up runs for each line: 1 pod of 10, 50 requests a second, errors that do not depend on each other.

| Errors of the release | Stopped in the first step | Errors seen, usually | In 99 of 100 runs below | Without the early look |
|---|---|---|---|---|
| all | 100% | 90 | 118 | **389** |
| 20% | 100% | 18 | 29 | 78 |
| 7.4% | 100% | 24 | 38 | 29 |
| 5% | 99.8% | 19 | 30 | 19 |
| 2% | 47% | 10 | 16 | 10 |
| 1%, which may be acceptable | 4% | | | |
| 0.5% | 0.1% | | | |

## What one run measured

The run of 24 November 2026, 22:11 UTC, of [pull request 1](https://github.com/oplf-svg/k8s-platform-lab/pull/1), one time each, 50
requests a second. One run shows that it works. It does not show how often. GitHub keeps
[its page](https://github.com/oplf-svg/k8s-platform-lab/actions/runs/45498599872) for 90 days, so until about 22 February 2027. The
numbers stay here.

| Release | Stopped by | Seconds in which it answered | Errors that clients saw | Calculated before |
|---|---|---|---|---|
| refuses every good request | the early look, at 92.9% wrong | 18.8 | 82 | 90, in 99 of 100 below 118 |
| 20% errors | the early look, at 14.1% | 14.0 | 13 | 18, below 29 |
| 7.4% errors | the long look, at 5.8% | 78.5 | 21 | 24, below 38 |
| slow, 3 seconds | the early look, at 100% slow | 19.3 | 0 | |
| ends 20% without an answer | unanswered, at 1.1% of all | 17.6 | 17 | |
| never ready, or ends at once | not ready in 120 seconds | never | 0 | |
| good | nothing, all five looks passed twice | stayed | 0 of 15,000 requests | |

In all eight together, 73,000 requests, both lists agreed in every line, and no request left late.

## What three runs measured with the program of webhook-platform

The signed image of commit `f0211ad` in the stand-in's place, in the night from 31 December 2026 to 1 January 2027, each release
one time in each run, 50 requests a second:
[pull request 7](https://github.com/oplf-svg/k8s-platform-lab/actions/runs/53052441492) (23:01 UTC),
[pull request 8](https://github.com/oplf-svg/k8s-platform-lab/actions/runs/53056732221) (23:39 UTC) and
[pull request 9](https://github.com/oplf-svg/k8s-platform-lab/actions/runs/53067334551) (01:11 UTC). GitHub keeps each page for 90 days.

| Release | Run | Stopped by | Seconds in which it answered | Errors that clients saw | Stand-in, same run |
|---|---|---|---|---|---|
| refuses every good request | first | the early look, at 91.9% wrong | 19.3 | 93 of 6,500 | 73 errors, 18.1 seconds |
| | second | the early look, at 93.5% wrong | 14.6 | 76 of 6,500 | 97 errors, 18.4 seconds |
| | third | the early look, at 94.1% wrong | 8.9 | 54 of 6,500 | 62 errors, 13.8 seconds |
| its file of feeds is not there | first | not ready in 120 seconds | never | 0 of 11,000 | 0 errors (ends at once) |
| | second | not ready in 120 seconds | never | 0 of 11,000 | 0 errors (ends at once) |
| | third | not ready in 120 seconds | never | 0 of 11,000 | 0 errors (ends at once) |
| good | first | nothing, all five looks passed twice | stayed | 0 of 15,000 | 0 of 15,000 |
| | second | nothing, all five looks passed twice | stayed | 0 of 15,000 | 0 of 15,000 |
| | third | nothing, all five looks passed twice | stayed | 0 of 18,000 | 0 of 15,000 |

Calculated before for the release that refuses: 90 errors, in 99 of 100 below 118. The first two runs sent 32,500 requests
each, the third 35,500, because its `good` went on for 360 seconds. In each, both lists agreed in every line and no request left
late. In the first run two answers of the old release, while the missing file was tried, took longer than 1 second; in the
second run three did, and one each in the two other releases; in the third run one in `good` and one in `dies`.

The second and third runs asked the pod without its file why it ended, `Could not find file '/etc/feeds/diesfeeds.json'`, and
tried the [walls around the database](../walls.md#around-the-database), 7 ways. Only the third had the cluster
[look at the image's signature](../walls.md#who-signed-the-program), and there the bad release that `refuses` went back while
policy-controller's way to the registry was cut. That the release which refuses was back sooner in it is not put down to that look: the stand-in of
the same run was sooner too, and it has no look. Three runs are not how often, and all releases came from one image: nothing here
tried a change from one build to another, or a fault of the program's own.

## What it lets through

- A release with 2% errors passes the first step every second time. The second step looks again, with half of the pods.
- Errors that come only after a while, or only for rare requests, pass.
- A release that leaves fewer than about one in ten of its own requests unanswered is under the 1% of all, and passes that rule.
- The looks trust the front. If it counts wrongly, only the clients can tell, so only the tests.
- The numbers are calculated. Runs are compared with them, and they change here if a run shows something else.
