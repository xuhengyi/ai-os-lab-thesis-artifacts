---
name: course-wiki-agent
description: Build and use a wiki-first course assistant from a course name plus optional course materials, lab code, and lab docs. Use this skill whenever the user asks to create a course wiki, convert a RAG teaching assistant into a wiki+agent model, support course Q&A, guide students through programming/OS/engineering labs, or generate assignment-safe hints instead of direct answers.
---

# Course Wiki Agent

Use this skill to turn course assets into a persistent markdown wiki that an agent can read before answering students. The goal is not to replace retrieval; it is to compile scattered course material, lab specs, code, tests, and teacher expectations into a durable middle layer with source anchors.

## Operating Principles

- Treat raw sources as immutable evidence. The wiki is a compiled view with links back to files, symbols, tests, and URLs.
- Prefer course-specific pages over generic web knowledge. Use public web sources only when local course materials are missing or the instructor explicitly allows them.
- Keep the assistant assignment-safe. For implementation or debugging questions, guide the student through observations, invariants, and tests; do not provide final code or complete patches.
- Every answer should include at least one concrete anchor: path, symbol, test, page title, or source URL.
- If evidence is weak, ask for the course, lab, code path, failing test, or error message before answering.

## Source Intake

Collect sources in this priority order:

1. Course name and local course materials: syllabus, lecture notes, slides converted to text/markdown, textbook excerpts allowed by the user.
2. Lab documents: lab specs, handouts, rubrics, guides, report templates, expected behavior docs.
3. Lab code: starter code, reference code, tests, scripts, CI configs.
4. Public web sources when local materials are missing: official course pages, official project docs, canonical textbook companion sites, upstream repository READMEs. Record URLs in the output report.

If the user gives only a course name and no materials, search the web first. Prefer official or instructor-maintained pages over blogs. Do not ingest copyrighted textbook chapters unless the user provided them or they are clearly licensed for reuse.

## Wiki Generation Workflow

For OS-Assistant, use the bundled generator:

```bash
python3 -m src.course_wiki_builder \
  --course-name "Operating Systems" \
  --materials <course-material-paths...> \
  --lab-docs <lab-doc-paths...> \
  --lab-code <lab-code-paths...>
```

The default output is:

```text
docs/course_wiki/generated/<course-slug>/
├── index.md
├── agent-guide.md
├── graph.json
├── manifest.json
├── labs/
└── concepts/
```

After generation, rebuild the assistant index:

```bash
python3 -m src.index_manager rebuild
```

Then run retrieval or answer demos in both variants:

```bash
python3 -m src.pipeline --question "<question>" --variant baseline --teaching-json
python3 -m src.pipeline --question "<question>" --variant optimized --teaching-json
```

## Required Wiki Page Shape

Lab pages should include:

- Learning position: where this lab fits in the course.
- Key concepts: terms extracted from specs, code, and tests.
- Invariants: must/should/required behavior and completion conditions.
- Code and test anchors: paths, symbols, tests.
- Common stuck signals: TODOs, failing tests, confusing symptoms.
- Socratic hint ladder: four levels from conceptual prompt to minimal implementation hint.
- Validation order: how the student should verify their own answer.

Concept pages should include:

- Related labs.
- How to explain the concept in this course.
- Where it appears in code/spec/tests.
- Common questions and self-check prompts.

The agent guide should encode:

- Wiki-first routing.
- Assignment-safe policy.
- When to answer, hint, ask for clarification, or switch to practice mode.

## Student Answer Policy

For concept questions:

1. State the concept briefly.
2. Map it to the course lab.
3. Cite the wiki/source anchor.
4. Ask one self-check question.

For code location questions:

1. Point to the file/function/test.
2. Say what role it plays.
3. Avoid giving a finished implementation.

For debugging questions:

1. Ask for the failing test or observed symptom if missing.
2. Identify the invariant likely being violated.
3. Give a staged checklist.
4. Stop before a complete patch.

For "give me the answer" or assignment-like requests:

1. Switch to hint-only.
2. Give the next thinking step and one verification target.
3. Invite the student to show their attempted reasoning or diff for feedback.

## Quality Checks

Before reporting completion:

- Confirm `manifest.json` reports nonzero source/page/lab counts.
- Open at least one generated lab page and verify it contains source anchors and a hint ladder.
- Rebuild the index or explain why it was not rebuilt.
- Compare baseline vs optimized/wiki-agent on at least one concept question and one lab-debug/code question.
- Note any missing materials, weak source coverage, or places where the wiki needs teacher curation.
