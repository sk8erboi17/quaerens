# AGENTS.md

Instructions for the agents that work on this repository.

## Language rule for source code, documentation and dialogue

- **Every comment in the code is written in Italian**: design comments, function comments, why/teacher/checklist/guide comments, chapter banners. This holds for the comments inside the test file too, and for the comments and docstrings of the scripts in `tools/fuzz/`.
- **Use English** for identifiers, file names, test names and descriptions, assertions, diagnostics, verdicts, reasons, summaries, proof documents, plot labels, documentation, descriptions of test data in `quaerens/tests/all.tex` and commit messages. Write new program messages in English from the start. Never disguise English text as a comment.
- **Preserve language as data.** User input, quotations, corpus examples, literal values and multilingual test inputs retain their original language. Generate dialogue in the language selected by the user or inferred from the conversation.

## Input rule for formal documents

The Math and CS document readers accept only the formal notation specified in `INSTRUCTION.md`. Formulas have explicit quantifiers, as in `\forall n \in \mathbb{N}\ (n \ge 5 \implies 2^{n} > n^{2})`. Exclude prose in every language, including "for every integer $n \ge 1$" after a formula, "Let ... Then ...", and predicates written in words ("is even", "divides"). Function study labels such as `\item[Domain]` and `\item[First derivative]` remain part of the document structure. Conversational input follows the separate rule below.

- **An exercise from a book is formalized by whoever transcribes it.** When an exercise comes from a book, a photo or any other source and is written in prose, the AI that transcribes it (Claude, ChatGPT or any other agent) writes it in the formal notation, following `INSTRUCTION.md`, before it enters `quaerens/tests/all.tex` or is given to the program. Every hypothesis and every quantifier of the prose must appear in the formula: the domain of each letter, the base case of an induction, the conditions on parameters.
- **The formalization must be faithful.** It says exactly what the book says, no more and no less; if the book's wording is ambiguous, the formalization chooses the reading the book's answer confirms, and the choice is recorded in the block's introduction. The original wording may be kept in a LaTeX comment (`% ...`) above the item, for reference.
- **What the notation cannot express does not enter in prose.** If an exercise cannot be written in the formal notation, the notation is extended (in the reading chapters of `main.c` and in `INSTRUCTION.md` together, with tests), or the exercise waits and is listed among those not yet handled. The reader never grows a prose form again.

## Conversation and formal verification

Keep Qwen4 in its separate local runtime. The formal engines and independent checker must build and run without model weights, training code or a GPU.

- **Use ordinary conversation.** Interpret intent, constraints, entities, roles, negation, missing information and references to earlier turns. A user can request mathematics or a program in ordinary language. Do not introduce `/math`, `/code` or `/cs` as gateways. Keep diagnostics and session controls separate from answering. A question, a request or a correction must never be silently stored as a new assertion.
- **Call specialists directly.** Pass structured mathematical relations, domains and goals to Math. Use its existing search, including compositional AND-OR search where applicable. Use CS for program structure, contracts and verification conditions. Never generate an intermediate LaTeX document to solve a chat request. Keep the external notation, document reader and independent checker intact. Surface material assumptions and clarify unresolved ambiguity.
- **Generate from knowledge.** No canned replies, hand-written answer patterns, hand-built program skeletons, per-example branches, fixed translations, language-to-language substitution tables or lookups of prepared solutions. Moving them into data files or splitting them into fragments changes nothing. Learn from attributable local corpora, documented signatures and aligned examples. Generate from explicit meaning and constraints using reusable operators or learned grammar. Keep syntax, escaping, validation and status reporting distinct from knowledge. If evidence is insufficient, expose the missing information.
- **Make learning testable.** Record sources and revisions, the examples that induced a rule, its scope and the premises of predictions. Persist session learning incrementally. Distinguish quotations, user declarations, uncertain observations, hypotheses and independently checked conclusions. A vector match or generated claim never becomes a fact or a proof by itself. Withhold the supporting examples in a control run to detect hidden defaults.
- **Learn both directions.** Use multilingual morphology, syntax, semantics and corpus statistics to parse and realize previously unseen combinations. For code, infer operations and types from knowledge, then compose and check the resulting program. A correct literal, well-typed call, successful compilation or sample run establishes only the property actually checked. Preserve independent verification for formalizable results.
- **Test the whole task.** For dialogue, test related turns, changes of subject, clarification and correction. For applications, decompose requirements into subgoals, compose operations through their interfaces, and check the assembled behavior against each requirement. Report unresolved requirements and failed checks. Keep the distinction between an example, a generated fragment and a working application.
- **Deliver verified increments.** Use offline C11. Report checks, failures and limitations. Preserve formal regression tests and keep generated answers separate from certificates.

### Generative fluency across domains

- **Apply the same standard to every answer.** Develop linguistic versatility in ordinary dialogue, narrative, technical teaching, mathematical explanations and programming. Share learned morphology, recursive syntax, reference resolution and sentence and paragraph planning across domains. Choose vocabulary, register, detail and order from the user's intent, expertise and prior turns. Reuse discourse skills from fiction while keeping fictional claims and stylistic conventions out of factual explanations.
- **Make new corpora change generation.** Use attributable examples to learn grammatical constructions, transitions, relations between participants, intentions and events, causal and temporal structure, stylistic and rhetorical choices and distributions of linguistic sequences. Connect learned patterns to planning, realization and comparison of original candidates. Index size, retrieval accuracy, quotations and next-word scores alone cannot establish progress in generation.
- **Preserve technical meaning.** Generate explanations from structured specialist results and supported premises. Read each candidate back and check entities, role order, definitions, symbols, units, domains, hypotheses, negation, dependencies, causal direction, exceptions and verification status where applicable. A fluent paraphrase must never turn a hypothesis into a fact, a witness into a general proof or a tested program into a verified one. Keep exact formal content and independent checks intact.
- **Measure transfer in the real chat.** Keep whole works and evaluation examples out of learning. Compare generation with and without the learned material on unseen topics in each supported language, including technical topics. Vary wording, requested depth, audience and follow-up questions. Assess faithfulness, clarity, cohesion, naturalness and useful variation separately from retrieval. Report failures, ties and regressions by language and domain.

### No shortcuts in interpretation, planning or generation

This rule applies from the first input token through the final output, including fallbacks and follow-up turns.

- Never encode a request, keyword, greeting, language name, symbol, source identifier or test value as a shortcut to a particular answer, program, library call or sequence of steps. A synonym list, translation table, regular expression, ranking bonus, hand-written scaffold or default choice that reconstructs that mapping is equally prohibited.
- General grammar, type rules, formal semantics, escaping and verification may constrain a candidate. They cannot supply the requested knowledge or silently choose the solution. A grammatical label, an identifier prefix, a nearby sentence or a vector score alone cannot establish intent or an operation's effect. Document any remaining hand-written assumptions and keep them separate from learned evidence.
- Infer the requested effect and its arguments, then select and compose compatible operations from documented evidence. Bind names from the selected records. Keep traceable links from generated clauses and calls to their evidence. Never promote a partial result to a complete answer. Ask for the missing constraint or report what remains unsupported.
- Test dependence on evidence through the real interface. Rename an operation in a controlled manual while preserving its type and documented effect, change the effect while preserving the name, and remove the relevant examples or signatures. The output must follow the changed evidence or abstain when support is lost. For language, vary the corpus, wording, role order and preceding turns independently. Keep evaluation cases out of training and report any failure or unchanged result that needs investigation.

### Research directions

Read the relevant sources in `local/research/` and inspect the available corpora in `local/research/symai/` before choosing a method. Describe adaptations explicitly and never attribute a substitute algorithm to a paper.

## Structure rule: two `.c` files, each organized like a book

The code lives in **two source files** in `quaerens/`:

- `main.c`: **all of Quaerens, as one program.** Its parts, in this order, each opened by a part banner:
  - the **plots**: a small matplotlib rewritten in C, which draws figures and writes them to PDF by itself (see the plot rule below);
  - the **common foundations**: errors, working memory, exact numbers (chapters 2 and 3);
  - **Quaerens Math**, the engine of mathematics. Everything that searches, computes, decides and checks again. The **reading of the LaTeX** stands inside it, at the point where it is first needed (chapters 8, 9, 14, 17, 21 and the notation chapters of each domain);
  - the **final document and the graph export** (chapters 41, 22 and 52);
  - **Quaerens CS**, the engine of programs (chapters C1–C12). It reads Hoare triples about programs written in its own small language, computes their verification conditions, has Quaerens Math prove them, and runs the programs with exact integers to look for an input that breaks the promise (see the programs rule below);
  - **Quaerens Physics**, which handles exact physical quantities, dimensions and affine equations.
  - `main()`. It handles mathematics by default, program triples with `--cs` and physical quantities with `--physics`.
- `checker.c`: the **independent checker** of the certificates (see the checker rule below).

The parts of `main.c` were separate files until 7 December 2026 (`plot.c`, `core.c`, `parser.c`, `output.c`, `cs.c`); the owner merged them into one. Do not create other `.c` files or separate headers unless explicitly asked.

How the parts fit together:

- **One compiler command.** `cc -std=c11 -O2 -o mathresearcher quaerens/main.c` builds the whole program. `main.c` includes `checker.c`, and of it uses only its entry function. The checker also compiles on its own: `cc -std=c11 -O2 -o checker quaerens/checker.c`.
- **Order is dependency.** A part uses only what stands above it in the file:
  - the foundations know nothing of statements;
  - the reading uses the foundations;
  - the engine uses the reading;
  - the document reports the verdicts;
  - Quaerens CS uses all of them;
  - `main()` comes last.

  Forward prototypes are not needed unless strictly necessary.
- **One file, separate responsibilities.**
  - A new grammar rule goes in the reading chapters.
  - A proof rule goes in the engine chapters.
  - A new way of writing the result goes in the document chapters.
  - A drawing primitive goes in the plot part.
  - Something every engine needs before knowing what it proves (an error, memory, an exact number) goes in the foundations.
  - A construct of the program language, or a rule about programs, goes in the CS chapters.

  The reading contains no proof rules, the document decides nothing, the plot part does not know what a statement is, the foundations know nothing of statements. If adding something requires breaking this, the abstraction is wrong.
- **Prefixes.**
  - The plot part keeps the prefix `pl_` (`Pl`, `PL_`).
  - Quaerens CS keeps `cs_` (types `Cs`, constants `CS_`) and its own chapter numbering (C1, C2, ...).
  - The checker keeps `ck_`, and `main.c` uses no name with that prefix.
- **The second engine uses the first, never the other way round.** Quaerens CS calls Quaerens Math through `prove()` and uses the reading and the exact numbers. Quaerens Math knows nothing of programs: only `main()` hands a file to Quaerens CS.
- **One numbering.** The chapters of `main.c` (the CS chapters apart) have one numbering, because comments, tests and READMEs cite the rules by number (17d, 18p). A chapter keeps its number wherever it stands.

Each file reads from beginning to end like a book, so it is divided into **chapters/paragraphs** in the order a reader needs them:

1. **Design comment at the top of the file** (see below): what the program does, how, and why with these choices. In `main.c` each part opens with its own design comment too.
2. **Table of contents of the chapters**, in a comment, right after the design comment.
3. **Numbered chapters**, each opened by a clearly visible banner, for example:

```c
/* =============================================================================
 * 3. PARSING DELL'INPUT
 * ============================================================================
 *
 * Breve introduzione al capitolo: che problema risolve, quali strutture usa,
 * cosa si assume vero quando si arriva qui.
 */
```

4. Typical chapter order: includes and constants → types and data structures → basic utilities → domain logic → I/O → `main()` at the bottom. Dependencies go from top to bottom: a chapter uses only what has already been presented above, so that forward prototypes are not needed unless strictly necessary. This holds between files too: an included volume uses only what stands in `main.c` above the line that includes it, and its design comment says what.
5. Inside each chapter, the code is divided into **paragraphs**: groups of related statements separated by a blank line and introduced by a comment (guide comment).

When you add code, put it in the right chapter. If no suitable chapter exists, create a new one and update the table of contents.

## Checker rule: `checker.c` stays small and independent

When the engine proves a statement it writes, where it can, a **certificate**: a text in a small, fixed language that contains the statement and the few data needed to check the proof again. `checker.c` reads the certificate and accepts or rejects it. Finding a proof is hard, checking it is easy: that is why the checker can be small, and why it can be trusted more than the engine.

- **Independence.** `checker.c` uses only the C standard library. It does not include `main.c` and uses none of its functions, types or variables: it has its own arithmetic, its own reader, its own polynomials. It must compile on its own, with `cc -std=c11 -O2 -Wall -Wextra -o checker quaerens/checker.c`, and its tests (chapter 25 of `quaerens/tests/all_tests.c`) compile with it alone, without the rest of the program, precisely to guarantee this.
- **The duplication is intended.** That `main.c` and `checker.c` both have a sum of polynomials is the point, not a defect, and the same goes for the reader: `checker.c` has its own and does not use the reading chapters of `main.c`. A review must not "remove the duplication" by moving code from one to the other or into a shared file.
- **One direction only.** `main.c` may include `checker.c` (so the project stays a single compiler command) and call only its entry function, the one that receives the text of a certificate and a work budget, and answers. The budget is the only thing the caller can set: it says how much the checker is willing to compute when checking a model again, never what it accepts; when the budget runs out the answer is "cannot check it". `checker.c` knows nothing of `main.c`. Its names carry the prefix `ck_`, so as not to clash with the program's.
- **Small.** Only what is needed to check enters the checker, never what is needed to search. No heuristics, no attempts: if accepting a certificate would require a search, it is the certificate that must carry the result of the search with it. The exception is what is decided by a finite and complete computation, which the checker can do by itself: a statement about sets by trying every region empty or not, a polynomial that does not vanish by trying the integers up to the root bound. Why the computation is complete must be written in a teacher comment.
- **Never weaken it to let a certificate through.** If the checker rejects the certificate of a proof, the engine is fixed, or the certificate is enriched. A new rule enters the checker only with its mathematical justification written in a teacher comment, and with tests showing that wrong certificates are still rejected.
- **Three answers.** The checker answers "accepted", "rejected" (a check failed) or "cannot check it" (the certificate uses something it does not know, the numbers are too large, or the work budget ran out). The third is not a yes.
- **What it certifies must be stated.** The design comment of `checker.c` states precisely the theorem that an accepted certificate proves, including the hypotheses (for example "where both sides are defined"). The engine must not present as certified more than that.

## Plot rule: the plot part of `main.c`, a small matplotlib in C

When the engine solves an exercise in one real variable, the program also draws its **plot**, and does so with its own code: the plot part of `main.c` is a minimal rewrite, in C, of the part of matplotlib needed here. Neither matplotlib, nor Python, nor any other library is used.

- **Without dependencies, and apart from the mathematics.** The plot part uses only the C standard library. It uses nothing that stands after it in `main.c` and does not know what a statement is. Its test (chapter 26 of `quaerens/tests/all_tests.c`) calls only `pl_` functions.
- **It writes the PDF by itself.** A figure becomes a page of a vector PDF, written byte by byte: objects, drawing streams, cross-reference table. Only the standard PDF fonts, which need not be embedded. No compression, no date: the same calls give the same file, byte for byte, and the tests check it.
- **The interface follows matplotlib**, with the prefix `pl_`: a figure, its panels, and on each panel lines (`pl_plot`), straight lines (`pl_axhline`, `pl_axvline`), bands (`pl_axvspan`), filled and hollow points (`pl_marker`), legend, ticks and titles; `pl_pdf_savefig` adds the page. Whoever knows matplotlib must recognize it. A function is added only when a plot of the program needs it.
- **The plot contains no mathematics of the domain.** What to draw is decided by the engine: the plot part receives numbers, colors and labels.
- **What the plot of an exercise shows.** One panel for each comparison of the condition, with the curves of the two sides; bands where that comparison **holds**; a dashed line where a side is not defined (the **domain**); at the bottom the number line with the **solution set** of the whole condition, with the endpoints filled if included and hollow if excluded, and the critical points on the ticks.
- **The plot illustrates, it does not prove.** Bands, excluded points and endpoints come from the sign table, that is from exact computations already checked; in the plot floating-point numbers only serve to trace the curves and never decide anything. If a row of the table was not confirmed by the independent check, no plot is made.
- **Every figure belongs to the explanation.** In proof PDFs, give each figure a number within its section, such as Figure 1.1 or Figure 1.2. Refer to it by that number in the passage that explains the mathematical step it illustrates. Tell the reader what the visual elements represent and how to read a specific verified step, result or witness from them. For example, follow the labelled edges of a Cayley graph to read off a product, or follow an upward path in a Hasse diagram to read off divisibility.
- **New mathematics figures are vector pages in the proof PDF.** Integrate them through the native plot library and the proof document. Their mathematical content comes from checked structured data.
- **The PDFs of the plots are results, not sources**: they stay next to the document that includes them, never in the repository.

## Solving rule: a solution is a result to be checked again

The program does not merely confirm the result printed in a book: it **solves**. A statement of the form `\{x \in \mathbb{R} \mid condition\}` asks for the solution set, and the verdict is `SOLVED`, with the solutions written as books write them (`x < -3 \lor x \ge 2`). The same holds for `\{x \in \mathbb{Z} \mid condition\}` with a condition made of congruences, whose solutions are residue classes (`x \equiv 16 \pmod{36}`): there the general method is to try every remainder, and the rules below apply in the same way. With a parameter, `\forall a \in \mathbb{R}\ \{x \in \mathbb{R} \mid condition\}`, the solutions are a list of cases on the parameter, and what is written must be read back in every case.

- **With the general method.** The solutions are read from the sign table, the same method that decides the statements `\forall x \in \mathbb{R}\ (\ldots)`. No solving formula for one type of exercise, no case recognized by its shape.
- **What is delivered is read back.** The written solutions are read back by the program's reader and compared with the table in every rational row: a `<` instead of a `\le` is an error just like a wrong proof. The solutions of a periodic condition, written with an integer `k` (`x = \frac{\pi}{6} + 2k\pi`), are read back as "there is an integer `k`" and compared with the condition at many values and at the written endpoints. Where reading back is not possible (a root that cannot be written with radicals) the verdict says so.
- **Wrong solutions in the tests.** For each type of exercise solved, `quaerens/tests/` contains the statements `\forall x\ (\text{condition} \iff \text{solutions})` with the right solutions, which must be proved, and those with solutions slightly wrong (an endpoint moved, an endpoint included instead of excluded, a piece forgotten), which must be declared false.
- **The books' results are data.** Exercises with a printed result enter the tests as statements; if the program and the book disagree, who is right is settled with a third computation, and the engine is not changed to make a result come out.

## Programs rule: Quaerens CS proves through Quaerens Math and runs to refute

Quaerens CS decides Hoare triples, `\{P\}\ C\ \{Q\}` (partial correctness) and `[P]\ C\ [Q]` (total correctness), about programs written in its own language: assignments, sequences, `\mathbf{if}`, `\mathbf{while}` with invariant and measure, `\mathbf{assert}` and `\mathbf{assume}`, over integer letters. The notation is specified in `INSTRUCTION.md`.

- **Its own language, no real one.** The language does not depend on C or on any other programming language or compiler, like the mathematics of the books. A new construct enters the language in the CS chapters of `main.c` and in `INSTRUCTION.md` together, with tests.
- **It proves nothing by itself.** The verification conditions are computed from the program (Nipkow–Klein, *Concrete Semantics*, 12.4) and each one is proved by `prove()` as a statement of Quaerens Math. `PROVED` requires that every condition has a certificate accepted by `checker.c`; a condition proved without a certificate leaves the triple `NOT PROVED`. If a missing proof rule is needed, it goes in the chapters of Quaerens Math, as a general rule of arithmetic, never as a rule about programs.
- **Every written condition is read back.** The text given to Quaerens Math is read again by the reader of Quaerens CS and compared with the computed condition: a forgotten bracket would prove another statement.
- **`FALSE` only with a run.** A triple is false only with an input from which the exact execution (the integers of the foundations, chapter 3) really ends with the postcondition false, an assertion failing or a letter leaving its set. The input is written in the verdict and can be run again. A false condition is not enough: it may say that the invariant is wrong, not the program; and a run that exceeds its step bound proves nothing, since it might end later.
- **Runs check the proofs.** The programs are also run on a window of small inputs: if every condition is certified but a run breaks the promise, one of the two parts is wrong, the verdict is `NOT PROVED` and the step counts as unjustified.
- **Tests.** For each construct, `quaerens/tests/all.tex` contains valid triples that must be proved, false triples that must be refuted by a run, and wrong annotations (an invariant too weak, a measure that does not decrease) that must stay `NOT PROVED`.

## Dependency rule: no external dependencies

**Do not introduce external dependencies** unless the user explicitly asks for them. This applies to third-party libraries, frameworks, additional build tools and code copied from other projects.

- Use only the C standard library (and, if necessary, the math library `-lm`).
- If you need a missing feature, write it in the file: a small version suited to the use case is worth more than a generic library.
- If you think a dependency is really necessary, **stop and ask the user**, explaining why, instead of adding it.
- The program compiles with a single compiler command: `cc -std=c11 -O2 -o mathresearcher quaerens/main.c` (`main.c` includes `checker.c`). Both engines are in it: `mathresearcher file.tex` for mathematics, `mathresearcher --cs file.tex` for programs. The checker also compiles on its own, with `cc -std=c11 -O2 -o checker quaerens/checker.c`.
- The LaTeX compiler, called by the document chapters to obtain the PDF of the final document, remains the only external thing the program relies on: without it, the `.tex` document is written anyway. Do not add others: the plots, in particular, are written by the plot part of `main.c`.
- **Deterministic.** The same input gives the same verdicts, proofs, documents, certificates and exports, on any machine. Nothing depends on the clock, on memory addresses or on the order in which the system hands things out.

  Budgets are counted in units of work, never in time: the clause-saturation search too (chapter 28u of `main.c`, 28u-8) moves between its phases after a fixed number of units, so a statement at the edge of its budget gets the same verdict on a fast machine and on a slow one.

## Native implementation rule: everything in C, nothing delegated

This is the owner's decision of 9 December 2026. It holds for every part of the program: the mathematics, Quaerens CS, the optimizer and the checker.

- **C11 only.** The engine, the optimizer and the checker are written in C11, with the compiler extensions the project already uses (for example `__int128`). No code in Python, C++, Rust, JavaScript or any other language enters the program.
- **Standard library and Quaerens' own infrastructure only.** Use the C standard library and what Quaerens already has: its exact numbers, its trees, its readers and its certificates. A missing piece is written in the file, reusing what exists rather than duplicating it.
- **Nothing delegated.** The program never hands a computation, a proof, a check or an optimization to an external program or service, for example Z3, SymPy, Mathematica, LLVM or Alive2. It never uses external APIs, cloud services, subprocesses or interpreters to implement an engine feature.
- **Where things go.** New features go in `main.c`. Their independent checks go in `checker.c`, which stays logically and implementationally independent of the code that produces the proofs (the checker rule).
- **Offline.** The program works offline and needs nothing installed at run time.
  - Build tools, git and development tools are allowed for building and developing.
  - The optional LaTeX compilation of documents stays separate from how the engine works.
- **What a result says.** A result always says which of these it is:
  - equivalence formally proved;
  - equivalence only checked by experiment;
  - cost improvement proved;
  - performance improvement measured (outside the program, never by it);
  - unknown or unsupported.

  Passing tests never makes a transformation "equivalent", and a benchmark never makes an algorithm "more efficient". When a proof does not close, the missing mathematical capability is added as a general method, never as a shortcut for one test.
- **When a task is complete.** Only when all of these hold:
  - it is written natively in C;
  - it is part of the engine's real path;
  - it has positive, negative and edge-case tests;
  - its certificates are checked independently;
  - it passes the relevant regression tests;
  - it needs no external program.

  A task that does not meet these criteria is never reported as complete.

## Fuzz tools rule: `tools/fuzz/`, outside the program and the tests

`tools/fuzz/` contains Python scripts that generate random statements and certificates and compare the program's answers with an **independent oracle**: a second way of establishing the truth, written in the script, which never calls the program to decide.

- **They are neither program nor tests.** The project compiles and the tests run without Python. It is a declared exception to the "C only" rule, like the LaTeX compiler for the PDFs: do not add others without asking.
- **Python 3 standard library only.** No packages to install. They are run with `python3 -I`, and the usage is written at the top of each script.
- **Fuzzing finds, tests pin down.** An error found by a script becomes a test in `quaerens/tests/all_tests.c`, with the statement or the certificate as data. A script does not replace a test.
- **When to use them.** After a change to the engine or to the checker, with new seeds. A `BUG` line means that the program proved a falsehood, or that the checker accepted a false certificate: it is the most serious case, and must be fixed before anything else. `SUSPECT` means that the oracle could not confirm within its window of numbers: it must be looked at by hand.
- **The oracle stays independent.** An oracle is not fixed by copying the engine's reasoning into it: if the two disagree, who is right is settled with a third computation.
- The files the scripts produce (statements, certificates, results) go in a work folder given as an argument, never inside the repository.

## Engine rule: always general-purpose, never hardcoded

The **engine** is everything that performs the **search**, the **computation** and the **production of the final result**. It must be **general-purpose**. It must never be hardcoded or specific to a problem, a theorem, a dataset or an example.

This holds for all three parts: the search does not follow fixed paths towards a known answer, the computation contains no formulas valid only for one case, and the final result is produced by the general method, never written by hand or prepackaged.

- The engine contains no knowledge of particular cases: no `if` on a known problem, no magic constants tied to an example, no shortcuts that work only for a specific input.
- Every problem enters the engine **as data** (input, definition, parameters), never as code in the engine. If supporting a new problem requires changing the engine, the abstraction is wrong: fix it.
- **Book exercises test general capabilities.** An exercise from a book checks what a general method can do; it is never a target to be reached on its own. When one is not decided, the question is which general rule is missing.
- **Methods compose.** Prefer a method that can be reused across domains, mathematical and computational, to one that serves a single domain: the arithmetic that proves the verification conditions of Quaerens CS is the same that proves the statements of Quaerens Math.
- If a particular case needs logic of its own, keep it **outside the engine**, in a separate chapter of the file (for example "problems/examples"), which uses the engine through its general interface.
- Do not cheat on the tests: a result obtained because the engine "already knows" the answer is worthless. The engine must get there with the general method.
- When a specific solution looks more convenient, ask yourself which general rule produces it, and implement that. Document the choice in a design comment.
- In review, check explicitly that no specific detail has leaked into the engine.

## Representation rule: explicit structures, traceable reasoning

LaTeX is how a problem comes in and how a result goes out. In between, what the engine knows lives in explicit data structures, so that it can be checked, reused and exported without reading text back. These principles are applied **progressively**: new code follows them, and existing code is brought closer when it is touched for other reasons. The roadmap is never stopped to rewrite the architecture.

- **Structured representation.** Every problem is represented by explicit data structures, independent of the notation it was written in. Where relevant, they keep:
  - expressions, operators, letters, their types and their domains;
  - hypotheses, definitions, lemmas and conclusions;
  - programs, commands, states and transitions;
  - contracts, invariants and termination measures;
  - the logical, mathematical and computational dependencies between all of these.

  Relations are identifiable, typed and directed, and keep the role and the order of their operands: `a < b` is not `b < a`, and in `a \bmod b` the divisor is not the dividend. A simplification never loses meaning. When an expression is rewritten, what the rewriting assumed (a domain, a case, a denominator that is not zero) stays recorded with it.
- **Dependencies.** Every intermediate result can be traced back to what it comes from.
  - In a proof, each step names its premises, the rule applied and the conclusion it gives, so that a proof is a directed acyclic graph of dependencies.
  - In a program, the dependencies between commands, data, conditions, control flow and contracts are kept; a program may be a graph with cycles, as a loop is.

  A node used by several steps is shared, not copied.
- **Traces of the reasoning.** The engine can record, in structured form:
  - the initial state of the problem;
  - the transformations done, and the rules and methods applied;
  - the intermediate results;
  - the attempts that failed, and why;
  - the counterexamples;
  - the certificates, and the checker's answer.

  Every result says which kind it is: a conjecture, a candidate solution, a proved conclusion, or a result not verified. The text of a proof or of a worked solution, written by the document chapters, is one rendering of that structure and never its only form: the text is derived from the structure, never the other way round.
- **Export.** What matters inside can be exported through a structured interface. That interface is documented, deterministic (the same input gives the same output, byte for byte) and versioned.
  - Elements carry consistent identifiers and explicit references to what they depend on.
  - Memory addresses are never persistent identifiers.
  - Exporting never requires reading back LaTeX, a PDF or the text of an explanation.
  - Writing an export belongs to the document chapters (52), like the document. The certificates of `--certificates` already work this way for what the checker needs.
- **Cost.** Recording traces and exporting structures can be turned off. When they are off, they cost no significant memory or time in an ordinary run. They reuse the trees and structures that already exist: no parallel representation of the same thing, and no abstraction without a concrete use.

## Rule on requested text files: always `.tex`

When the user asks for a text file (for example "make me a `.txt` of X of type Y" to put in `quaerens/tests/`), the agent **does not produce a `.txt`: it produces LaTeX**. `.txt` files no longer exist in the project. If they are data for the tests, they become a block of `quaerens/tests/all.tex`.

- A block of `quaerens/tests/all.tex` opens with the line `% FILE: <name>`, stands in the `\section` of its domain and has a `\subsection` with the title, a short introduction (what it is for, what it puts to the test in the engine, what result its test prints) and a `\begin{enumerate}` with one `\item` per element, the formula in `$\displaystyle ...$`, in the formal notation of `INSTRUCTION.md` (see the input rule).
- Outside the list no `\item` may appear: the program's reader takes as a statement everything that follows an `\item`. A block of the body does not contain `\end{document}` either, which would close the document halfway. Data that are not exercises (a reference document, a long certificate) stay at the bottom, after `\end{document}`, where LaTeX does not read, preserved byte for byte.
- Before adding a block, read a block already present in the same domain and follow the same structure.
- Mathematics is always in LaTeX syntax, never in Unicode or ASCII art. No non-standard packages.
- A file requested outside the tests is a complete `article` document with `amsmath`/`amssymb`, a title, a short introduction and the same list.
- If the program itself produces output documents (for example the final result), it uses the same `.tex` convention, writing them with the C standard library only: that is the job of the document chapters of `main.c`. Plots are not text: they are pages of a PDF written by the plot part, which the `.tex` document includes.
- Certificates (option `--certificates`) are not documents: they are data for `checker`, in its notation, and stand in a `.cert` file. In the tests, certificates are written inside the checker tests (chapter 25 of `quaerens/tests/all_tests.c`); one too long for a string is a block at the bottom of `quaerens/tests/all.tex`, after `\end{document}`, where LaTeX does not read.

## Test rule: in `quaerens/tests/`, two files only

`quaerens/tests/` contains two files: `all_tests.c`, with all the tests, and `all.tex`, with all the data the tests read. The agent writes the tests there, never next to the main source and never inside a `.c` file of the program, and adds no other files to `quaerens/tests/`.

- The program stays in its two files; the source-file rule applies to the program's code, not to the tests.
- `all_tests.c` reads like a book, like the program's files: one chapter per domain, and in the chapter one paragraph per test, a function `static int test_<name>(void)` that returns 0 if the test succeeded. A test stands in the chapter of the domain to which the problem it checks belongs, not in a generic container. If a new domain is needed, a chapter and a `\section` of `all.tex` are added.
- The tests of the engine itself (search, computation, production of the result) stand in the engine's chapter, and check the general behavior without referring to a specific problem.
- `all.tex` is a LaTeX document: one `\section` per domain and one block for each data set (see the rule on text files). A test reads a block by name with `read_domain_file()`; when it must give the program the name of a file, it writes it with `place_data()` in the temporary folder where it runs.
- The test file builds with the engine and separately with `checker.c` alone. The launcher compiles the latter with `-DCHECKER_ALONE` when needed. Use `--list` to find group names. Follow the build cycle below from the repository root.
- The tests of the plot part (chapter 26) check the structure of the PDFs written (every reference points to the right object, the stream lengths are true), that the same calls give the same file, and that each primitive leaves the expected drawing in the file.
- The checker tests (chapter 25) use only `checker.c`: right certificates that must be accepted and, above all, wrong certificates that must be rejected (an altered step, a changed number, a statement different from the one proved).
- A new test must also be added to the `tests[]` table (chapter 28), with the part in which it compiles. All the tests are in the same file to compile, so a name defined at file level in one test cannot be defined in another too: functions shared by several tests stand once in chapters 2 and 3, and a name specific to a test that another uses for something else carries the test's prefix (`limit_check_requests`). The macros of a test hold only in its paragraph: at the end come their `#undef`s.
- The tests introduce no external dependencies: no test framework, only standard C (simple assertions and a non-zero exit code on failure). The launcher and `place_data()` use POSIX (`fork`, `waitpid`, `mkdir`, `chdir`), and only they do.
- Particular cases live in the tests, as data given to the engine. They are never copied into the engine to make a test pass.
- Anti-regression tests against false proofs are needed too (see the correctness rule), always in the right domain.
- When fixing a bug, add a test that reproduces it and confirm the failure before applying the fix.

### Build and test cycle

1. **During implementation**, compile with `-O0` and run only the directly affected groups. Include dependent callers and relevant checker groups when changing shared logic. Replace the example group below with the groups for the current change. Reuse this binary for fixture-only edits. Rebuild whenever the compiled sources or flags change.

   ```sh
   build=$(mktemp -d)
   cc -std=c11 -O0 -Wall -Wextra -Werror -o "$build/focused" quaerens/tests/all_tests.c &&
     "$build/focused" engine/test_values_at_points
   ```

2. **For the reviewed candidate**, compile afresh with `-O2` and run the complete suite without group filters. Check the exit status, all registered groups and the independent checker build. Keep the results with the exact revision.

   ```sh
   build=$(mktemp -d)
   cc -std=c11 -O2 -Wall -Wextra -Werror -o "$build/full" quaerens/tests/all_tests.c &&
     "$build/full" --jobs 9
   ```

3. If a candidate fails, reproduce the failure with the affected groups, correct it and repeat the full check on the new candidate. For an optimization-specific failure, also reproduce it with `-O2`. A focused pass is intermediate evidence. Reuse the full result only for the identical verified revision with unchanged inputs and build settings.

## Correctness rule: the engine must never prove a falsehood

**Every time** you work on the engine, or run the engine on a statement, you must make sure that **it is not proving something false**. A "proof" of a false statement is the worst possible bug, worse than a crash: the engine must prefer not answering to answering wrongly.

- **Independent check of the result:** every proof produced must be checked with a method different from the one that generated it (for example a step-by-step check of each deduction, or a numerical or exhaustive check on small cases). An unchecked result is not a result.
- **Certificate:** where the certificate language covers the statement, the verdict "proved" requires that `checker.c` has accepted the certificate. A rejected certificate is an engine error: the verdict becomes "not proved", and the statement becomes a test. Where the language does not reach, the verdict must say that the certificate is missing.
- **Search, computation and verification stay separate.** The code that finds a proof or a solution is not the code that checks it, and the checker stays independent of both (see the checker rule).
- **A certificate checks its conditions, not where they come from.** An accepted certificate proves the conditions written in it. Two other questions are separate, and are answered separately:
  - whether those conditions were generated correctly from the problem (the verification conditions of a program, the cases of a sign table), checked by reading them back and by runs;
  - whether the formalization says what the book says, settled by the input rule.

  A verdict never presents one of these as another. A property is not called proved while any condition it needs is unverified.
- **Tests on false statements:** `quaerens/tests/` must contain **false** statements (known counterexamples, formulas with a wrong coefficient, inequalities that hold only for some `n`). The engine must reject them or report that it cannot prove them, never "prove" them.
- **Anti-regression tests:** besides the generic false statements, `quaerens/tests/` must contain anti-regression tests that prevent the engine from being pushed, by a future change, into proving something false. Every time the engine proves (or risks proving) a falsehood, the statement that caused it becomes a permanent test that must stay rejected. These tests are neither deleted nor weakened to let a change through: if they fail, the engine is fixed.
- **Every step must be justified:** the engine applies only valid deduction rules and declares the hypotheses used. No tacit steps, no undeclared assumptions, no divisions by zero or ignored domains.
- **When in doubt, fail honestly:** if the engine cannot prove a statement, it returns "not proved", not a positive outcome and not an attempt passed off as a proof.
- **Floating-point numbers never decide on their own.** In the engine they appear only as endpoints of intervals widened outwards at each operation (chapter 24 of `main.c`), which surely contain the true number: a sign or an order is derived from an interval only when it is certain, otherwise the answer is "don't know". They serve to order numbers such as `\ln 3` and `\frac{\pi}{6}` and to check the rows of a table again; they never prove an equality. A comparison between two `double`s to decide something is an error.
- **Check false statements throughout the [build and test cycle](#build-and-test-cycle).** Include the affected negative controls in each focused run at `-O0`. Run every group at `-O2` on the reviewed candidate and verify that no false statement has become "proved". A simplification or an optimization that lets a falsehood through is a regression.
- **Report honestly:** when reporting the result of a task, say clearly what was checked and how, and what was not.

## Architecture rule: two searches that compete, one checker, readability afterwards

Quaerens decides a statement with two complementary searches and a single system of verification and explanation:

```
statement (LaTeX: hypotheses, domains)
        -> certified normalization
        -> proof search  |  counterexample search      (they compete)
        -> independent checker (the proof or the counterexample, against the original statement)
        -> reconstruction of a readable proof or counterexample
        -> PROVED | DISPROVED | UNKNOWN
```

- **Certified normalization.** The statement is brought to the shared normal form (chapter 59 of `main.c`) once, before the searches. Each normalization step either is checked by `checker.c` or is recorded in the certificate, so that the checker can relate what it checks to the statement as written, not only to its normal form.
- **Proof search.** The prover and the native mathematical methods of Quaerens Math (sign tables, ideals, saturation, Fourier-Motzkin, integration, induction, the methods of each domain) look for a proof.
- **Counterexample search.** The search for models and counterexamples looks for a refutation: finite models, exact evaluation at points, step functions, runs of programs with exact integers, and every certified refutation a domain offers.
- **They compete; they are not chained.** Neither search waits for the other to give up. The engine never first proves a statement and then looks for a counterexample to the same statement under the same hypotheses: a correctly proved statement has none, and the counterexample search is not a check of a proof. What checks a proof is the checker.
- **Competition is deterministic.** The two searches are interleaved in fixed slices of work units, in a fixed order, never by wall-clock time or by threads that race. The first certified answer wins. The same input gives the same verdict, with the same certificate, on any machine.
- **One checker.** The proof or the counterexample that wins is checked by `checker.c` against the original statement. A rejected certificate is an engine error: the search goes on, or the answer is UNKNOWN. It is never PROVED or DISPROVED.
- **Readability afterwards.** The readable proof or counterexample is reconstructed after the search, from the certified structure (the representation rule): the steps are simplified and explained, never added without being checked. The reconstruction never slows the search, and turning it off changes no verdict.
- **Three outcomes.**
  - **PROVED**: a proof whose certificate is accepted.
  - **DISPROVED**: a counterexample, or a refutation, whose certificate is accepted. The program prints FALSE.
  - **UNKNOWN**: neither, with the reason. The program prints NOT PROVED, or UNSUPPORTED when the statement is outside what the engine reads or handles.

  A request (`\{x \mid ...\}`) is answered SOLVED when its solutions are proved and read back (the solving rule). The output is human-readable, with the formal certificate when there is one.
- **Where no certificate reaches.** A verdict without a certificate says so, as the correctness rule requires. There the independent check of the correctness rule (numbers, exhaustive small cases) stays as a guard against errors of the engine. It is not part of the counterexample search, and it never turns UNKNOWN into PROVED.
- **Applied progressively.** Like the representation rule, this is the target architecture. New methods are written as one of the two searches, with their certificate. Existing dispatch code is brought toward it when it is touched for other reasons, without stopping the roadmap to rewrite it.

## Simplicity rule: minimal code

Write the minimum code that solves the problem correctly and readably.

- No features that were not asked for, no generalizations "for the future", no parameters or options that nobody uses.
- No premature abstractions: introduce a function, a struct or a macro only when it removes a real duplication or makes the code clearer.
- Prefer simple and direct solutions to clever ones. If a simple solution is enough, say so in a design comment (see below).
- Fewer lines does not mean better code: readability and comments are not to be sacrificed for brevity.

## Mandatory review before completing a task

**Before declaring a task done, reread all the code you touched** (and the code around it) and do a critical review with two goals:

1. **Remove needless complexity**: dead code, unused variables and parameters, superfluous special cases, impossible branches, useless indirections, duplications.
2. **Find where to abstract better**: repeated logic that deserves a function, responsibilities mixed in a single function, names that do not say what they do, chapters of the file that no longer reflect their content.

Constraints of the review, so as not to make things worse:

- **No sub-optimization**: do not make the code slower or more wasteful of memory just to simplify it, especially in critical loops. If a less simple choice is motivated by performance, keep it and explain it in a why comment.
- **Prevent regressions.** After a simplification or refactoring, follow the [build and test cycle](#build-and-test-cycle). Compile without warnings and compare the results with those from before the change.
- If you cannot verify that a refactoring is safe, do not do it and report it to the user.
- Update comments, the table of contents and the design comment according to what the review changed.

## Comment rule

Comments are part of the code, not an addition. Write them for the future reader (who may be yourself in six months): they serve to **reduce the cognitive load** and to explain what the code alone cannot say. A well-written comment is also a test: if you cannot explain a behavior, there is probably a hole to fix.

"The code explains itself" is not enough. Many comments do not say *what* the code does, but *why* it does it, or why it does it this way instead of the way that would seem more natural.

### Kinds of comment to write

1. **Function comments**: above every function (and macro, struct, block with an interface of its own). They describe the contract, parameters, return value, side effects, error cases. Whoever reads the caller must be able to treat the function as a black box without reading its body. When you change the function, update the comment at the same time.

   **Every `struct` (and `enum`, `union`, `typedef`) must have a comment** that says:
   - **which abstraction it serves**: which concept of the domain or of the engine it represents and what role it has in the program;
   - **what it refers to**: what an instance denotes (e.g. "an expression", "a search state") and, field by field, what each member means, with units, valid ranges, invariants and who owns the memory pointed to.

   ```c
   /* Rappresenta <astrazione>: <cosa indica una singola istanza>.
    * Invariante: <condizioni sempre vere>. */
   struct Example {
       int n;      /* Numero di elementi validi in 'v'. */
       double *v;  /* Elementi, posseduti dalla struct. */
   };
   ```

2. **Design comments**: at the top of the file and at the start of important chapters. They explain the general approach, the algorithms chosen, the tricks used and, if the solution looks too simple, which alternatives were considered and why this one is enough. Simplicity must appear as the fruit of reasoning, not of laziness.

3. **Why comments**: they explain the reason for a statement even when *what* it does is obvious. Mandatory when the order of operations matters, when a line looks movable but is not, or when there is a non-obvious constraint (invariants, numerical stability, edge cases, past bugs).

4. **Teacher comments**: this is a mathematics project. When the code uses a concept, a theorem, a formula or an algorithm the reader may not remember, **teach it in the comment**: state the result, justify the steps, give the hypotheses, and if needed a reference. When an algorithm has several cases, describe the cases in the comment with labels (`3a`, `3b`…) and reuse the same labels in the code that implements them.

5. **Checklist comments**: where a change here requires a change elsewhere (adding a case to an `enum` and to a table, respecting a call order, etc.) leave an explicit warning: `Warning: se aggiungi X, aggiorna anche Y()`.

6. **Guide comments**: a short comment before each paragraph of code that says what is about to happen. They give rhythm, divide the code into sections and confirm to the reader that they understood correctly. They are encouraged, but must be quicker to read than the code they introduce.

   When working with APIs with implicit state (stacks, buffers, iterators, indices), **annotate the state after each step**, for example `/* Stack: a, b, c */`, so that the reader does not have to reconstruct it in their head.

### Kinds of comment to avoid

- **Trivial comments**: comments that cost more effort than the code they describe. Forbidden: `i++; /* incrementa i */`.
- **Backup comments**: no old code commented out "just in case". There is git. If the code is not ready, it is not committed.
- **Debt comments** (`TODO`, `FIXME`, `XXX`, "hack"): to be avoided. If truly unavoidable, they must be specific (what is missing, when it would be needed, where to intervene) and must be reported to the user at the end of the work. Better to explain in the design comment why something is not there yet and where it would be added.

### Practical rules

- A comment that explains a fixed bug or a regression ("we move it here because before…") is a good comment: add it when you fix.
- Comments and code must stay consistent: if you change the behavior, change the comment. A stale comment is worse than no comment.
- Write to be read by programmers who are not experts in the mathematical domain too: teacher comments serve this purpose.
- Do not add decorative or repetitive comments; every comment must earn its place by reducing the reader's effort or by conveying information the code does not have.

## Git history rule: in English, one commit per goal

The history of the repository reads as a list of goals reached, not as a work diary.

- **In English.** Title and body of every commit message are in English.
- **Few commits, one per goal.** A commit gathers a completed goal (a family of rules with its tests, a new type of exercises solved, a reorganization of the files), not an intermediate step: no "update main.c", no save commits halfway through the work.
- **The message states the goal.** The title names it; the body lists what went in (citing rules and chapters by number) and the state of the tests.

## Before delivering

- Is the project still made of its two files (`main.c` and `checker.c`), everything in the right part and chapter of `main.c`, with no external dependencies that were not asked for?
- Does `checker.c` compile on its own and use nothing of the rest of the program? Do the plot part and the foundations still use nothing that stands after them in `main.c`? Has `checker.c` not been weakened to let a certificate through?
- Have the written solutions been read back, and are the tests with wrong solutions still rejected? Do the plots show only what the sign table established?
- Is the engine still general-purpose, with nothing hardcoded or specific to a problem?
- Does real chat handle unseen requests without specialist commands? Check whether the submitted formal statements reflect what was asked and which conclusions were certified.
- Have shortcuts been ruled out in intent recognition, operator selection, generation and fallback paths? Does changing the evidence change the result for the right reason?
- Does new code keep its data in explicit structures, with the premises and the rule of each step identifiable? Does every result say whether it is proved, a candidate, a conjecture or not verified?
- If traces or exports were added, can they be turned off at no significant cost? Are they deterministic, with identifiers that are not memory addresses?
- Are the new or updated tests in `quaerens/tests/all_tests.c`, their data in `quaerens/tests/all.tex`, and do they all pass? Does `quaerens/tests/` still contain only these two files?
- Does the engine prove nothing false? Results checked independently and tests on false statements all rejected?
- For formal reasoning, is every new method one of the two searches (proof or counterexample), interleaved by units of work, with its result checked by `checker.c` against the original statement, and its readable form reconstructed afterwards?
- Is every new exercise written in the formal notation of `INSTRUCTION.md`, with no prose?
- Did I do the review: needless complexity removed, abstractions improved, no regressions or sub-optimizations?
- Are the design comment and the table of contents up to date?
- Are comments in Italian, diagnostics and documentation in English, and multilingual data and generated dialogue handled according to the language rule?
- If there is a commit: message in English, one completed goal per commit?
- Does every new function have its function comment?
- Does every new `struct` say which abstraction it serves and what it refers to?
- Does every non-obvious choice have its why comment? Does every non-trivial mathematical concept have its teacher comment?
- No trivial comments, no commented-out code, no unexplained TODOs?
