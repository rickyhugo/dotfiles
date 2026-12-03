---
name: huen-mode
description: huen-mode hands work to an orchestrator agent that drives a swarm agent of cheap parallel workers and wakes this session once, with the result. Use when the user says "huen-mode", as in "build it in huen-mode".
---

# huen-mode

Three agents, one T3 thread each. Work flows down as briefs. One thing flows back up to you: the orchestrator agent's final report.

| Agent              | Thread                          | Default target (`providerInstanceId` / `model`, options)                                                                                                         | Job                                                                             |
| ------------------ | ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Main agent         | this one                        | the session's own                                                                                                                                                | Brief the orchestrator agent, hold the thread Working, open the draft PR, relay |
| Orchestrator agent | one child of this thread        | `claudeAgentUltra` / `claude-fable-5-2`, `effort: high`; the instance moves with Limits. Fallback: `codex` / `gpt-6.2-astra`, `reasoningEffort: high`            | Contract, briefs, checks, final report                                          |
| Swarm agent        | one child of the orchestrator's | `opencode` / `google-vertex-global/deepseek-ai/deepseek-v4.1-flash-1017-maas`, `variant: thinking`. Fallback: `opencode` / `openai/gpt-6.2-sol`, `variant: high` | Parallel subagents sized to the task, ten or more on a real build               |

You are the main agent. `<skill>` is this file's folder as an absolute path.

## Overrides

The user may retarget the orchestrator agent or the swarm agent by name at any point: "orchestrator agent on opus xhigh", "swarm agent: gemini neon, low". An override changes provider, model or options, and holds for the rest of the session until the user changes it again. The table is the default for a new session, and the one place to change it for good.

- **Before a run:** use the overridden target in step 1.
- **During a run, orchestrator agent:** `t3_thread_configure` on the orchestrator thread. It takes effect on that thread's next turn.
- **During a run, swarm agent:** `t3_thread_send` the new target to the orchestrator thread, which applies it to the swarm thread before its next round.

Confirm every override against `orchestrator_capabilities` before applying it, and tell the user in one line what now runs where.

## Thread names

hugo tells the three threads apart in his T3 inbox by the start of their titles, so each one keeps its prefix for as long as it exists: `[main]`, `[orchestrator]`, `[worker]`.

- **This thread:** before step 2, read its title with `t3_thread_read` and, if the prefix is missing, `t3_thread_update` with `action: "rename"` to `[main] <the title it has>`.
- **Orchestrator thread:** titled `[orchestrator] <goal in a few words>` when you create it.
- **Swarm thread:** the orchestrator agent titles it `[worker] <goal in a few words>`.

A thread's `link` prints the title without the brackets. That is display only: `title` in `t3_thread_read` is the real one. Rename a thread only with its prefix kept.

## The hold

hugo wants this thread to read as Working in T3 for the whole run, and to stop only when it needs him or is done. A running delegate does not keep that state on its own, and waiting on it turn by turn would spend this agent's tokens on nothing. So the main agent keeps a hold: a background shell that only sleeps, marked with `t3_background_wait`. This use is his explicit ask.

- **Take it:** start `sleep 600` as a background shell, then call `t3_background_wait` with its task id.
- **Keep it:** the hold survives your turns. Answering the user mid-run leaves it in place. It runs out every 10 minutes and wakes you: that wake is a check-in. Do it, then take a new hold.
- **Release it:** `t3_background_wait` with `waiting: false` for that id, then stop the shell. Release only when the next move is the user's: the run is done, or it needs his input.

## Check-ins

A run can stall with no wake-up at all: a hung tool call, a lost completion, a swarm round that never returns. hugo has seen the main agent wait on such a run indefinitely, so every 10 minutes the hold wakes you to look.

- **Look.** Read the newest item of the orchestrator thread and of the swarm thread, `t3_thread_read` with `view: "activity"` and `limit: 1`. The swarm thread's id is the `childThreadId` in `<run>/state.md`. Note each thread's `status` too, from the `thread` object of the same read. Also list what under `<run>` changed in the last 10 minutes: `find <run> -newermt '-10 minutes' -type f`. Write the two item ids to `<run>/check-in.md`. Then run `python3 <skill>/limits.py --self <your providerInstanceId>`.
- **Dead without a wake-up.** The orchestrator thread's `status` is `failed` or `interrupted`, so its wake-up was lost, and waiting longer finds nothing: a thread that failed stays quiet, and the stall rule below would take 20 minutes to notice. Act at once. If its newest error names a usage limit, follow Limits **Spot** and **Switch**. Any other error is Failures. A swarm thread that is `failed` or `interrupted` while the orchestrator waits on it is a failed round: send the Check-in message below, naming the swarm thread's error.
- **Limit near.** The orchestrator's instance shows `out`, or under 5% left, while its thread is still working or waiting. Switch it now as Limits **Switch** does, with `t3_thread_configure` only: it applies on the thread's next turn, so that turn does not start on a subscription that cannot finish it. Send no Resume message, since no turn has died. Tell the user in one line.
- **Moving** means either item id differs from the last check-in, or a file changed. Take a new hold and end the turn, saying nothing to the user.
- **Done without a wake-up.** The orchestrator thread is idle and its newest item is its final report. Read it with `task_status` and go on as if it had woken you.
- **Stalled, first time.** Nothing moved. `t3_thread_send` to the orchestrator thread:

  ```
  Check-in: nothing in this run has moved for 10 minutes. Read <run>/state.md. Read the swarm thread's status first: if it is failed or interrupted, follow the swarm failure rule in <skill>/orchestrator.md at once. If a swarm round is stuck, cancel it and dispatch its briefs again. If you are blocked, say so. Otherwise carry on.
  ```

- **Stalled, second time in a row.** The orchestrator agent is hung. `task_cancel` its delegate task, then send the Failures message. This counts as a failure there, so the Failures retries and limits apply from here.

Tell the user only when the run moves to Failures, in one line.

## Limits

hugo has several Claude subscriptions. Each is its own provider instance with the same models, so the orchestrator agent can move between them, and the run continues when one reaches its usage limit.

`python3 <skill>/limits.py --self <your providerInstanceId>` ranks them by the usage each has left right now. It reads the numbers T3 already polls for its own usage display, so it costs nothing. `left` is the room in the tightest window that applies to the model, `out` is a subscription at its limit with the time it comes back, and `checked` is the age of the numbers. `--self` ranks your own subscription last among the usable ones: the run needs you alive to finish. Your instance is `inheritedProviderInstanceId` in `orchestrator_capabilities`. Add `--model <id>` when the orchestrator agent's model is not the table's.

- **Pick.** In step 1, run it. Start on the table's instance, or the user's override, while that one has 20% or more left. Otherwise start on rank 1.
- **Spot it.** The orchestrator agent's wake-up arrives as `failed` where a report should be. Its text starts `Claude API rate limit reached` and quotes the limit, as in `You've hit your 5-hour limit · resets 4:10pm (Europe/Stockholm)`. Note the reset time. Any other failure is not a limit: see Failures.
- **Switch.** Run the script again and take the highest rank that is not the instance that just failed: the numbers can lag a few minutes and still show it with room. `t3_thread_configure` on the orchestrator thread: that instance, the same model and options. Then `t3_thread_send` to it:

  ```
  Your subscription reached its usage limit, and you now run on another one. Read <skill>/orchestrator.md again and follow its Resume section. Run dir: <run>
  ```

  Keep the hold. Tell the user in one line which subscription ran out, when it resets, and what the orchestrator agent runs on now.

- **Remember.** The switch holds like an override. An instance that failed stays out until its reset time, whatever the script says, for this run and for later ones in the session.
- **All out.** Every Claude subscription is at its limit: the script ranks none usable, or each one has failed. Move the orchestrator agent to the table's fallback, hugo's latest GPT Astra in Codex: if `orchestrator_capabilities` with `search: "astra"` lists a newer `gpt-<version>-astra` under `codex` than the table's, use that one. `t3_thread_configure` on the orchestrator thread, then send the Switch message. Keep the hold, and tell the user in one line that the run is on Astra and when the first Claude subscription is back.
- **On Astra.** It stays for the rest of the run, and goes into the final report. A limit there reads differently: any `failed` wake-up that names a usage or rate limit counts. Then nothing is left: release the hold and tell the user when the first Claude subscription is back. When he says to continue, switch to it and send as above.
- **No numbers.** If the script fails or every row says `STALE`, go by failures alone: try the instances `orchestrator_capabilities` lists, your own last.
- **Your own limit.** Nothing here catches it: this session stops mid-turn, and hugo restarts it on another subscription. The hold is gone and the run may have moved on without you. Read where the orchestrator agent stands with `task_status`, then retake the hold or go on to step 4.

## Failures

A wake-up that is `failed` and names no limit is a crash or a provider error. Retry before you involve the user, and keep the hold while you do:

1. `t3_thread_send` to the orchestrator thread:

   ```
   Your last turn failed: <the error text>. Read <skill>/orchestrator.md again and follow its Resume section. Run dir: <run>
   ```

2. If that turn fails too, move the orchestrator agent to the next rank as Limits **Switch** does, or to Astra when no rank is left, and send the same message.
3. A third failure in a row ends the retries. Release the hold and give the user the three errors.

The count starts over when a wake-up is not a failure.

The swarm agent failing is the orchestrator agent's to handle: it retries, then moves the swarm thread to the table's fallback, and says so in its report.

## Conflicts

hugo does not want to be asked about merge conflicts. A branch that conflicts with its base is work for the run, like a red check, and the run clears it without him.

- **Find them.** `git fetch origin <base>`, then `git merge-tree --write-tree --name-only HEAD origin/<base>`. Exit 1 means conflicts, with the files listed. It touches nothing in the checkout.
- **Resolve them.** Take the hold if you do not have it. Run `git merge origin/<base>`, which leaves the conflicted files marked, then `t3_thread_send` to the orchestrator thread:

  ```
  The branch conflicts with <base>. A merge is in progress in the checkout, and these files carry conflict markers: <files>. Follow the Conflicts section of <skill>/orchestrator.md.
  ```

  Its report wakes you. Give it the root check of step 4, then stage the resolved files, commit the merge and push. Find again: the base may have moved meanwhile.

- **Watch.** `watch_pull_request` on the PR, `until: "checks"`, so a conflict that appears after the run wakes you. This is hugo's explicit ask, and it stands in place of unwatching at handback. On a conflict wake, find and resolve as above, then tell him in one line what was merged. On any other wake, say in one line what happened and do nothing more unless he asks. Once the PR is merged or closed, `unwatch_pull_request`.

Only a `BLOCKED` from the orchestrator agent brings a conflict to hugo: the two sides want things that cannot both hold, and choosing is his.

## Steps

1. **Resolve the targets.** Take the table's defaults, apply the session's overrides and the Limits rotation, and confirm both agents against `orchestrator_capabilities`. A target the listing lacks ends the run: tell the user which one. A substitute model is a different run. The default swarm model's `google-vertex/` twin is the `eu` region, which answers 404 for it. The swarm fallback is hugo's latest GPT Sol in opencode: if `orchestrator_capabilities` with `search: "sol"` lists a newer `openai/gpt-<version>-sol` under `opencode` than the table's, use that one.

2. **Brief the orchestrator agent.** Make the run directory first, outside the checkout and with a short path: `mktemp -d /tmp/huen-XXXX`. It is `<run>` from here on, and it is how a resumed orchestrator agent finds its place. Then one `delegate_task`: `mode: "async"`, its target with options, title `[orchestrator] <goal in a few words>`. The child starts with no history, so the kickoff is everything it knows:

   ```
   Read <skill>/orchestrator.md before anything else.

   Goal: <one sentence>
   Mode: poteto-mode
   Request: <the user's words, verbatim>
   Context: <paths to read, decisions made in this conversation, constraints>
   Done when: <the check the user would accept>
   Run dir: <run>
   Swarm agent: providerInstanceId `<instance>`, model `<model>`, options <options or none>
   Swarm fallback: providerInstanceId `<instance>`, model `<model>`, options <options or none>
   ```

   `Mode: poteto-mode` runs the orchestrator agent under pstack's `pstack-poteto-mode` skill, and is the default. Drop the line when the user asks for a plain orchestrator agent, as in "huen-mode, no poteto".

   Done when the tool returns a `childThreadId`.

3. **Take the hold**, then tell the user the build is running and name the orchestrator thread by its `link`. The build is silent until its wake-up, apart from the Check-ins. Meanwhile answer whatever else the user asks, leave the build's files to the build, and read the orchestrator thread only when the user asks about progress.

4. **Ask for the root check.** The orchestrator agent's completion carries its final report. hugo wants the problem, issue or feature fixed at its root, with no lazy patch and no one-off workaround, so nothing is committed until the orchestrator agent has answered for that. Keep the hold and `t3_thread_send` it:

   ```
   Root check. Follow the Root check section of <skill>/orchestrator.md and answer for the work as it stands. Pass limit: 2.
   ```

   The pass limit is 2 unless the user names another for the run, as in "huen-mode, 5 root passes". It is the cap on how many times the orchestrator agent may read the diff and fix what it finds before it must stop.

   Its answer wakes you as the report did. Only one answer lets the work through:
   - `ROOT: yes`, with the cause and the `file:line` that removes it. Go on to step 5.
   - `BLOCKED`, with the one question only the user can answer before a root fix is possible. No PR: go to step 6 with the question.
   - `ROOT: stuck`, when the pass limit ran out with a patch still in the diff. No PR, and you reach out to hugo yourself, at once:
     - Release the hold.
     - Send a push notification if you have a tool for one, such as `PushNotification`: one line, under 200 characters, starting `huen-mode stuck:` and naming the work.
     - Open your message with `Needs you: not fixed at the root after <n> passes`. Then each patch that remains with its `file:line`, what each pass tried, and what the root fix would take. The rest of step 6's relay comes after that.

     What happens next is his call: more passes, a different approach, or stop.

   - Anything else is not an answer. That covers a `yes` missing the cause or the line, a `no`, and a workaround named as acceptable. Send it back, saying what is missing, and wait again. Two send-backs at most: a third bad answer counts as `ROOT: stuck`.

   A patch is never shipped and never listed as open. hugo's rule is that only root fixes go into a PR, and the pass limit bounds how long the run tries for them.

   The orchestrator agent fixes what it finds before it answers, so the answer may carry a new final report: use the newest. Every new report gets its own root check. A report that is a blocker only the user can clear skips this step and the next.

5. **Open the draft PR.** The work sits uncommitted in the checkout. Saying "huen-mode" is the user's standing go-ahead for this step.
   - Commit exactly the files the report lists, on a branch of their own when the checkout is on the default branch.
   - Find conflicts with the base, and resolve them as Conflicts says, before the PR exists.
   - Push, open the PR as a draft, and link it to this thread.
   - The body is the report: the goal, what was built, the root check's answer, each check with its result, what is open. Red checks go first.
   - No PR when the user said "no PR" for this run, the work is outside a git repo, or the repo has no remote. Say which.

   Done when the PR's URL exists, or the reason there is none is stated.

6. **Relay the wake-up, release the hold, and watch the PR.** The watch is the turn's last tool call. Give the user the PR link, what was built, the root check's answer, each check with its result, and everything left open, as reported. For a blocker, give the question the orchestrator agent needs answered.

The user's answer to a blocker, and any later change to the same work, goes to the same orchestrator thread with `t3_thread_send`, so the run stays three threads. Take the hold again and continue from step 3. The result goes to the same PR as a new commit.
