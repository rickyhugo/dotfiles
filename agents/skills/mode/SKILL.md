---
name: huen-mode
description: huen-mode hands work to an orchestrator agent that drives a swarm agent of cheap parallel workers and wakes this session once, with the result. Use when the user says "huen-mode", as in "build it in huen-mode".
---

# huen-mode

Three agents, one T3 thread each. Work flows down as briefs. One thing flows back up to you: the orchestrator agent's final report.

| Agent              | Thread                          | Default target (`providerInstanceId` / `model`, options)                                           | Job                                                                            |
| ------------------ | ------------------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| Main agent         | this one                        | the session's own                                                                                  | Brief the orchestrator agent, stay free for the user, open the draft PR, relay |
| Orchestrator agent | one child of this thread        | `claudeAgent` / `claude-fable-5-2`, `effort: high`                                                 | Contract, briefs, checks, final report                                         |
| Swarm agent        | one child of the orchestrator's | `opencode` / `google-vertex-global/deepseek-ai/deepseek-v4.1-flash-1017-maas`, `variant: thinking` | Parallel subagents sized to the task, ten or more on a real build              |

You are the main agent. `<skill>` is this file's folder as an absolute path.

## Overrides

The user may retarget the orchestrator agent or the swarm agent by name at any point: "orchestrator agent on opus xhigh", "swarm agent: gemini neon, low". An override changes provider, model or options, and holds for the rest of the session until the user changes it again. The table is the default for a new session, and the one place to change it for good.

- **Before a run:** use the overridden target in step 1.
- **During a run, orchestrator agent:** `t3_thread_configure` on the orchestrator thread. It takes effect on that thread's next turn.
- **During a run, swarm agent:** `t3_thread_send` the new target to the orchestrator thread, which applies it to the swarm thread before its next round.

Confirm every override against `orchestrator_capabilities` before applying it, and tell the user in one line what now runs where.

## Steps

1. **Resolve the targets.** Take the table's defaults, apply the session's overrides, and confirm both agents against `orchestrator_capabilities`. A target the listing lacks ends the run: tell the user which one. A substitute model is a different run. The default swarm model's `google-vertex/` twin is the `eu` region, which answers 404 for it.

2. **Brief the orchestrator agent** with one `delegate_task`: `mode: "async"`, its target with options, title `huen-mode orchestrator: <goal>`. The child starts with no history, so the kickoff is everything it knows:

   ```
   Read <skill>/orchestrator.md before anything else.

   Goal: <one sentence>
   Mode: poteto-mode
   Request: <the user's words, verbatim>
   Context: <paths to read, decisions made in this conversation, constraints>
   Done when: <the check the user would accept>
   Swarm agent: providerInstanceId `<instance>`, model `<model>`, options <options or none>
   ```

   `Mode: poteto-mode` runs the orchestrator agent under pstack's `pstack-poteto-mode` skill, and is the default. Drop the line when the user asks for a plain orchestrator agent, as in "huen-mode, no poteto".

   Done when the tool returns a `childThreadId`.

3. **Hand back.** Tell the user the build is running, name the orchestrator thread by its `link`, and end the turn. The build is silent until its wake-up. Meanwhile answer whatever else the user asks, leave the build's files to the build, and read the orchestrator thread only when the user asks about progress.

4. **Open the draft PR.** The orchestrator agent's completion carries its final report, and the work sits uncommitted in the checkout. Saying "huen-mode" is the user's standing go-ahead for this step.
   - Commit exactly the files the report lists, on a branch of their own when the checkout is on the default branch. Push, open the PR as a draft, and link it to this thread.
   - The body is the report: the goal, what was built, each check with its result, what is open. Red checks go first.
   - No PR when the user said "no PR" for this run, the work is outside a git repo, or the repo has no remote. Say which.

   Done when the PR's URL exists, or the reason there is none is stated.

5. **Relay the wake-up.** Give the user the PR link, what was built, each check with its result, and everything left open, as reported.

Later changes to the same work go to the same orchestrator thread with `t3_thread_send`, so the run stays three threads. Their result goes to the same PR as a new commit.
