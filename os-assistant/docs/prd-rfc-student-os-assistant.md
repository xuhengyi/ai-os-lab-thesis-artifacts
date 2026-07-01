# OS-Assistant Student Product PRD + RFC

Status: Historical draft v1
Audience: Product, Frontend, Backend, Retrieval/ML, Teaching Staff
Author: Codex
Date: 2026-04-10

> Historical note:
> This document captures the pre-June design target and contains statements
> about gaps that were later closed in the final student-product convergence.
> For the current shipped state, use `../README.md` and
> `../../docs/june-report-verification.md` as the authoritative entry points.

## 1. Document Purpose

This document defines the target product and technical design for evolving `OS-Assistant` from a course-specific RAG backend into a student-facing operating systems learning product.

It combines:

- PRD: why the product should exist, who it serves, what it must do, and how success will be measured
- RFC: how the system should be structured, what components are needed, and what engineering work must be delivered

## 2. Executive Summary

`OS-Assistant` already shows clear value on lab-specific questions because it can ground answers in course specs, code, and tests. That is its competitive edge over directly asking a general-purpose LLM.

However, the current system is not yet a trustworthy student product. It still behaves like an internal RAG service:

- the root URL is not a student entry point
- API docs are exposed, but there is no real learning UI
- some generic concept questions are handled awkwardly
- internal trace persistence can crash user requests
- evidence presentation is retrieval-centric rather than learning-centric

The target state is a student-facing teaching assistant that helps users:

1. understand an OS concept
2. map it to the current course lab
3. find the right implementation location
4. know what “done” looks like
5. know the next action to take

## Part I. PRD

## 3. Problem Statement

Students in operating systems courses usually oscillate between three sources:

- lecture notes and lab specs
- code and tests
- generic LLMs

This produces three failures:

- course materials are authoritative but slow to search
- code and tests are precise but hard for beginners to interpret
- generic LLMs are fluent but often not aligned with the specific course scaffold, naming, grading criteria, or expected implementation path

`OS-Assistant` should solve this by becoming the best first-stop interface for course-grounded OS learning.

## 4. Product Positioning

### 4.1 Product Definition

`OS-Assistant` is a teaching assistant for one specific operating systems curriculum.

It is not:

- a general chat product
- a generic code assistant
- a plain search box over documents

It is:

- a lab-aware OS learning assistant
- a concept-to-implementation bridge
- a course-grounded debugging and explanation tool

### 4.2 Core Differentiator

The core advantage over a general LLM is not “better reasoning in the abstract.” It is:

- stronger course alignment
- explicit grounding in spec, code, tests, and guide documents
- ability to answer “what should I do next in this course”

## 5. Target Users

### 5.1 Primary User

OS course beginner student.

Typical traits:

- understands some programming but is weak on systems concepts
- struggles to connect abstract OS ideas to the current lab
- often knows the symptom but not the right file, function, or validation method

### 5.2 Secondary Users

- teaching assistants diagnosing common student confusion
- instructors identifying systemic friction in labs and handouts

## 6. User Needs

### 6.1 Student Needs

- “Explain this concept simply.”
- “Tell me where this lives in the current lab.”
- “Tell me what I actually need to change.”
- “Tell me how I know I am done.”
- “Help me debug without giving random guesses.”
- “Remember what chapter or lab I am talking about.”

### 6.2 Instructor Needs

- “What are students repeatedly getting wrong?”
- “Which lab steps are under-explained?”
- “What concepts are causing the most clarification loops?”

## 7. Product Goals

### 7.1 Primary Goals

- Make course-specific answers measurably more useful than direct general-LLM answers.
- Reduce time from question to actionable next step.
- Increase answer trust via precise evidence and explicit lab grounding.
- Provide a stable, student-safe interface with no internal-engineering failure exposure.

### 7.2 Non-Goals

- Full general OS tutoring across arbitrary curricula
- Replacing official specs or grading scripts
- Providing unrestricted solution generation for every assignment
- Becoming a universal IDE coding copilot

## 8. Success Metrics

### 8.1 User-Facing Metrics

- Lab-question helpfulness score versus general LLM baseline
- Percentage of answers that include an actionable next step
- Percentage of answers that include a correct implementation location
- Student-reported “I know what to do next” rate
- Clarification rate on generic concept questions

### 8.2 System Metrics

- User-visible 500 rate: target 0
- P50 response latency for standard questions: less than 4 seconds
- P95 response latency: less than 8 seconds
- Successful evidence attachment rate
- Retrieval-to-answer grounding consistency score

### 8.3 Teaching Metrics

- Top repeated misconceptions per lab
- Labs with highest follow-up depth
- Labs with highest debugging demand

## 9. Core User Journeys

### 9.1 Journey A: New Student, No Context

User says:

> 我完全不会操作系统，这门课应该怎么开始？

Expected outcome:

- system gives a learning path, not a clarification wall
- maps first concepts to recommended labs
- provides a concrete first task

### 9.2 Journey B: Specific Lab Implementation Question

User says:

> task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？

Expected outcome:

- explain the core reason
- point to relevant spec/guide/code
- identify implementation location
- tell the student how to validate the behavior

### 9.3 Journey C: Debugging

User says:

> 我输出 Hello, world! 了，但程序没有正常退出

Expected outcome:

- infer likely lab context if possible
- identify likely mistake classes
- suggest ordered checks
- explain what success looks like

### 9.4 Journey D: Concept Question in Course Context

User says:

> 线程和进程本质区别是什么？请结合这门课讲

Expected outcome:

- answer the concept directly first
- then map it into current labs or course artifacts
- avoid blocking on clarification unless truly required

## 10. Product Requirements

## 10.1 P0 Requirements

### A. Student-Facing Entry

- `GET /` must render a real student UI, not 404
- the first screen must expose:
  - chat panel
  - lab/chapter selector
  - example prompts
  - session history
  - evidence/context side panel

### B. Stable Teaching Answer Format

Every answer must follow a normalized structure:

1. one-sentence conclusion
2. concept explanation
3. course mapping
4. next step

For implementation/debug questions, add:

- relevant files
- likely functions/modules
- validation method
- common mistakes

### C. Error Safety

- no internal trace persistence issue may crash the answer path
- if memory, tracing, rerank, or post-processing fails, the user still receives a degraded but valid answer
- all user-visible failures must be phrased in student-friendly language

### D. Context Transparency

The UI must show the assistant’s inferred context:

- current chapter/stage
- current lab/experiment
- inferred task type: concept, implementation, debug, comparison

Users must be able to edit this context manually.

### E. Evidence Presentation

Evidence must be displayed as cards, not raw retrieval snippets.

Each evidence card must show:

- source type: spec/code/test/guide
- why it is relevant
- file path
- short explanation of what to look at
- “ask about this” follow-up action

### F. Generic Concept Handling

For broad questions, the system must:

- answer directly first
- add “in this course, this maps to...”
- avoid unnecessary clarification unless multiple incompatible scopes exist

## 10.2 P1 Requirements

- answer mode switch:
  - explain simply
  - locate code directly
  - hint only
- learning path mode for beginners
- debug workflow mode
- misconception library per lab
- confidence explanation
- teacher dashboard with question clusters and misconception hotspots

## 10.3 P2 Requirements

- persistent student learning profile
- practice mode with self-check questions
- assignment-safe “minimal hint” strategy
- course-version awareness
- teacher configuration console for corpus and policy control

## 11. UX Requirements

## 11.1 UX Principles

- lead with usefulness, not system cleverness
- never make beginners feel they asked the wrong question
- use course context as a benefit, not a gate
- prefer fewer, stronger references over many weak ones
- always end with a clear next action

## 11.2 Interaction Rules

- do not begin with a clarification question if a safe first-pass answer is possible
- do not expose raw retrieval traces in student UI
- do not overload the answer with noisy symbol lists
- do not confuse general OS theory with lab-specific implementation requirements

## 12. Acceptance Criteria

### Product Acceptance

- a student can open the root URL and immediately use the product without API knowledge
- the top 20 lab questions produce course-grounded answers with at least one actionable next step
- generic OS questions no longer default to awkward clarification when a reasonable answer is possible
- every answer has a visible evidence section and next-step section

### Reliability Acceptance

- no user-visible 500s in a 100-query mixed regression suite
- trace or memory write failures do not break request completion

## Part II. RFC

## 13. Current System Assessment

Observed strengths:

- good value on course-specific lab questions
- useful session grounding on follow-up questions
- existing retrieval stack already supports multiple routes and traces

Observed issues from direct evaluation:

- `GET /` returns 404 instead of a student UI
- `/docs` exists but is Swagger, not a product surface
- some generic concept questions enter a clarification path too early
- evidence selection can include noisy or weakly relevant symbol emphasis
- trace persistence can crash the request path due to non-JSON-serializable objects

Specific reliability issue observed:

- trace persistence currently uses raw `json.dumps(trace, ensure_ascii=False)` in `src/session_store.py`
- this can fail when `trace` contains `datetime`

## 14. Proposed System Architecture

The system should evolve into five layers:

1. Student Web App
2. Teaching Answer Orchestrator
3. Retrieval and Grounding Layer
4. Pedagogical Post-Processing Layer
5. Telemetry and Instructor Analytics Layer

## 14.1 Student Web App

Responsibilities:

- session creation and continuation
- lab/context selection
- rendering structured teaching answers
- evidence exploration
- answer mode toggles
- retry and degradation messaging

Recommended stack:

- lightweight frontend mounted from FastAPI or separate SPA
- preserve current API as backend contract

## 14.2 Teaching Answer Orchestrator

Responsibilities:

- determine intent and learning goal
- infer or accept scope
- route to answer strategy
- guarantee stable answer schema
- apply degradation policy if a subsystem fails

New requirement:

Introduce an explicit answer contract object that is stable even if internal trace structures change.

## 14.3 Retrieval and Grounding Layer

Responsibilities:

- scope-aware retrieval
- concept retrieval for broad questions
- implementation retrieval for lab questions
- guide/spec/test prioritization
- parent context assembly

Recommended change:

Split retrieval strategies into explicit modes:

- concept mode
- implementation mode
- debugging mode
- completion criteria mode

## 14.4 Pedagogical Post-Processing Layer

Responsibilities:

- rewrite grounded answer into a teaching structure
- generate “what this means in this course”
- produce next-step recommendations
- suppress noisy evidence and low-value symbols
- attach misconceptions and validation steps

This layer should be separate from raw generation so product formatting does not depend on retrieval internals.

## 14.5 Telemetry and Instructor Analytics Layer

Responsibilities:

- aggregate question types
- aggregate labs with highest confusion
- track misconception frequency
- track fallback/degradation events

Student-facing privacy rule:

- no developer trace should be exposed directly to student users

## 15. Frontend Proposal

## 15.1 Page Layout

Main layout:

- left rail:
  - course stage/lab selector
  - sample questions
  - session list
- center:
  - chat thread
  - composer
- right rail:
  - evidence cards
  - current inferred context
  - next-step checklist

## 15.2 Answer Card Design

Each answer is rendered as:

- Conclusion
- Why
- In This Lab
- What To Do Next
- Evidence
- Common Mistakes

Optional blocks:

- Validation
- Debug Checklist
- Related Questions

## 16. Backend Changes

## 16.1 API Additions

Keep existing APIs, add student-facing endpoints and normalized payloads.

Recommended additions:

- `GET /` -> student app
- `GET /v1/catalog/labs` -> available labs/stages and sample prompts
- `PATCH /v1/sessions/{session_id}/context` -> allow manual context correction
- `GET /v1/instructors/analytics` -> aggregated teaching insights

## 16.2 Answer Schema Evolution

Current answer schema is close, but should be extended to include explicit UI-oriented fields:

- `summary`
- `course_mapping`
- `validation_steps`
- `debug_checks`
- `misconceptions`
- `context_inference`
- `degraded_reason` (internal + optionally user-safe)

## 16.3 Trace and Persistence Safety

All persisted trace payloads must be normalized before storage.

Required changes:

- introduce a trace serializer that converts `datetime` and any non-JSON-native objects into JSON-safe forms
- ensure storage failures do not fail the request path
- move trace write to a best-effort side effect with fallback logging

## 16.4 Fallback Policy

The response pipeline must use explicit degradation order:

1. full grounded teaching answer
2. grounded answer without trace persistence
3. grounded answer without advanced rerank
4. retrieval-only student-safe answer
5. polite failure message with suggested rephrasing

At no point should internal exceptions leak to student-facing output.

## 17. Retrieval Improvements

## 17.1 Retrieval Modes

Define dedicated retrieval modes:

- concept retrieval
- implementation retrieval
- debugging retrieval
- pass-criteria retrieval
- comparison retrieval

## 17.2 Ranking Priorities

For lab questions, ranking priority should be:

1. current lab guide/spec/rubric
2. relevant tests
3. relevant student-visible workspace code
4. upstream code if needed
5. general teaching docs

For broad concept questions:

1. concept-teaching documents
2. course-specific mapping documents
3. representative lab artifacts

## 17.3 Evidence Filtering

Add an evidence filter to:

- drop weakly related symbol lists
- suppress implementation references that do not support the actual answer
- enforce a small number of high-value references

## 18. Pedagogical Logic Improvements

The answer planner should explicitly distinguish:

- “student needs concept understanding”
- “student needs file/function location”
- “student needs pass criteria”
- “student needs debugging help”

This must control not only retrieval, but also answer shape.

Required planning behaviors:

- generic question: answer first, narrow second
- implementation question: locate first, explain second
- debugging question: diagnose first, teach second
- completion question: define success criteria first

## 19. Data and Content Requirements

The corpus should be enriched with explicit metadata for:

- lab phase
- experiment
- student-visible vs teacher-only visibility
- task type
- completion criteria
- common misconceptions
- recommended prerequisites

Recommended new curated assets:

- misconception notes per lab
- “what success looks like” notes per lab
- concept-to-lab mapping sheets
- sample debugging playbooks

## 20. Quality and Evaluation Plan

## 20.1 Regression Suite

Create a fixed benchmark covering:

- beginner questions
- lab implementation questions
- debugging questions
- concept questions
- follow-up questions
- ambiguous questions
- failure-path questions

## 20.2 Evaluation Dimensions

Beyond retrieval metrics, add human and rubric evaluation for:

- course alignment
- actionability
- beginner readability
- correctness of implementation mapping
- usefulness of validation guidance

## 20.3 Baselines

Every major release should compare:

- current production variant
- plain RAG baseline
- direct general-purpose LLM answer

## 21. Rollout Plan

### Phase 1: Stabilize and Expose Student Entry

Deliver:

- root-page student UI
- trace persistence hardening
- fixed answer template
- better generic question handling

### Phase 2: Improve Pedagogy

Deliver:

- beginner mode
- debug mode
- misconception library
- richer evidence cards

### Phase 3: Instructor Value

Deliver:

- analytics dashboard
- content tuning workflow
- curriculum version controls

## 22. Risks

- overfitting too hard to course context and becoming awkward on broad questions
- exposing too much implementation detail and accidentally becoming a solution generator
- noisy retrieval artifacts reducing student trust
- adding frontend product polish without fixing grounding reliability first

## 23. Open Questions

- What answer detail is acceptable for assignment integrity?
- Which teacher-only documents should never be surfaced or indexed into student flows?
- Should the student UI be embedded in FastAPI or separated as a dedicated frontend app?
- Should analytics be built into the same database or moved to an event sink?

## 24. Ideal End State

The ideal final product behaves like this:

- a student opens the root URL and immediately sees a usable learning assistant
- the assistant understands the current lab context without being brittle
- a broad concept question gets a clear answer first and a course mapping second
- a lab question gets a specific implementation location, pass criteria, and validation path
- a debugging question gets an ordered troubleshooting flow
- every answer ends with a concrete next action
- instructors can see where students repeatedly struggle
- internal retrieval and trace complexity remains invisible to student users

## 25. Immediate Implementation Checklist

- build `GET /` student UI
- fix trace serialization and make trace persistence best-effort
- normalize answer schema for product rendering
- add evidence card shaping and validation-step generation
- improve generic concept routing
- create a first regression set of 20 to 30 canonical student questions
