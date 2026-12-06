# AGENTS.md

Instructions for the agents that work on this repository.

## Language rule: comments in Italian, everything else in English

- **Every comment in the code is written in Italian**: design comments, function comments, why/teacher/checklist/guide comments, chapter banners. This holds for the comments inside the test file too, and for the comments and docstrings of the scripts in `tools/fuzz/`.
- **Everything else is in English**: identifiers (variables, functions, types) and file names; tests (test names, descriptions, error messages and assertions); everything the program prints or writes (verdicts, reasons, errors, the summary, the proof document, the text in the plots); the documentation (`README.md`, `INSTRUCTION.md`, `README2.md`, this file); the descriptions of the data blocks in `tests/all.tex`; commit messages.
- A new message of the program is written in English from the start. A comment is never translated into English, and English text is never written as a comment to dodge the rule.

## Input rule: the program reads only the formal notation

The program reads statements written in the formal notation specified in `INSTRUCTION.md`: LaTeX formulas with explicit quantifiers, such as `\forall n \in \mathbb{N}\ (n \ge 5 \implies 2^{n} > n^{2})`. It does not read prose, in any language: no "for every integer $n \ge 1$" after a formula, no "Let ... Then ...", no predicates written in words ("is even", "divides"). The section labels of a function study (`\item[Domain]`, `\item[First derivative]`, in English) are the structure of the document, not mathematics, and stay.

- **An exercise from a book is formalized by whoever transcribes it.** When an exercise comes from a book, a photo or any other source and is written in prose, the AI that transcribes it (Claude, ChatGPT or any other agent) writes it in the formal notation, following `INSTRUCTION.md`, before it enters `tests/all.tex` or is given to the program. Every hypothesis and every quantifier of the prose must appear in the formula: the domain of each letter, the base case of an induction, the conditions on parameters.
- **The formalization must be faithful.** It says exactly what the book says, no more and no less; if the book's wording is ambiguous, the formalization chooses the reading the book's answer confirms, and the choice is recorded in the block's introduction. The original wording may be kept in a LaTeX comment (`% ...`) above the item, for reference.
- **What the notation cannot express does not enter in prose.** If an exercise cannot be written in the formal notation, the notation is extended (in `parser.c` and `INSTRUCTION.md` together, with tests), or the exercise waits and is listed among those not yet handled. The reader never grows a prose form again.

## Structure rule: seven `.c` files, each organized like a book

The code lives in **seven source files**, one per responsibility:

- `main.c`: **Quaerens Math**, the engine of mathematics. Everything that searches, computes, decides and checks again lives here, together with `main()`.
- `cs.c`: **Quaerens CS**, the engine of programs. It reads Hoare triples about programs written in its own small language, computes their verification conditions, has Quaerens Math prove them, and runs the programs with exact integers to look for an input that breaks the promise (see the programs rule below).
- `core.c`: the **common foundations** of the engines: errors, working memory, exact numbers (chapters 2 and 3). It knows nothing of statements: no LaTeX, no trees, no proof rules.
- `parser.c`: the **reading of the LaTeX**. It turns the text into trees (expressions, statements about sets, statements with quantifiers, solution sets) and finds the `\item`s of a `.tex` file. It contains no proof rules.
- `output.c`: the **generation of the final document**. It writes the `.tex` with statements, proofs, solutions and plots, and has it compiled into a PDF. It decides nothing: it reports what the engine established.
- `plot.c`: the **plots**. A small matplotlib rewritten in C, which draws figures and writes them to PDF by itself (see the plot rule below).
- `checker.c`: the **independent checker** of the certificates (see the checker rule below).

Do not create other `.c` files or separate headers unless explicitly asked.

How they fit together:

- **One compiler command per engine.** `main.c` includes `core.c`, `parser.c`, `output.c`, `plot.c` and `checker.c`, each at the point where it is needed. `cs.c` includes `main.c` (and with it the rest) at its top, renaming its `main()`; when `main.c` is already there, as in the tests, `cs.c` recognizes it from the macro `QUAERENS_MATH` and does not include it again. No other file includes anything.
- **Two independent programs: `checker.c` and `plot.c`.** They use only the C standard library, know nothing of the rest of the program and compile on their own. Their names carry a prefix (`ck_`, `pl_`) so as not to clash with the program's, and `main.c` uses only their interface. `checker.c` is independent because whoever checks a proof must not share code with whoever produced it; `plot.c` because drawing has nothing to do with the mathematics of the statements.
- **One independent library: `core.c`.** It uses only the C standard library and compiles on its own (its test, chapter 27 of `tests/all_tests.c`, compiles with it alone), but it is not a program: it has no `main()`, and `main.c` includes it where its two chapters stood. Its names carry no prefix, because they are the common vocabulary of the engines (`fail`, `arena_alloc`, `frac_add`). `checker.c` does not include it: the checker keeps its own arithmetic.
- **Two volumes of the same book: `parser.c` and `output.c`.** They are not programs of their own: `main.c` includes them at the right point, and they use what `main.c` and `core.c` have already presented above that point (errors, memory, exact numbers; for `output.c` the verdict too). The chapter numbering is one for `main.c`, `core.c`, `parser.c` and `output.c`, because comments, tests and READMEs cite the rules by number (17d, 18p): a chapter that changes file keeps its number.
- **The second engine uses the first, never the other way round.** `cs.c` calls Quaerens Math through `prove()` and uses the reading functions of `parser.c` and the exact numbers of `core.c`; `main.c` knows nothing of programs. All the names of `cs.c` carry the prefix `cs_` (types `Cs`, constants `CS_`), so as not to clash with those of `main.c` and of the tests, which include both. Its chapters are numbered on their own (C1, C2, ...).
- **Everything in its own file.** A new grammar rule goes in `parser.c`, a proof rule in `main.c`, a new way of writing the result in `output.c`, a drawing primitive in `plot.c`, something every engine needs before knowing what it proves (an error, memory, an exact number) in `core.c`, a construct of the program language or a rule about programs in `cs.c`. If adding something requires touching the wrong file (the reader deciding a statement, the document recomputing a result, the plot knowing about inequalities, `core.c` knowing about statements), the abstraction is wrong.

Each file reads from beginning to end like a book, so it is divided into **chapters/paragraphs** in the order a reader needs them:

1. **Design comment at the top of the file** (see below): what the program does, how, and why with these choices.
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

- **Independence.** `checker.c` uses only the C standard library. It does not include `main.c` and uses none of its functions, types or variables: it has its own arithmetic, its own reader, its own polynomials. It must compile on its own, with `cc -std=c11 -O2 -Wall -Wextra -o checker checker.c`, and its tests (chapter 25 of `tests/all_tests.c`) compile with it alone, without the rest of the program, precisely to guarantee this.
- **The duplication is intended.** That `main.c` and `checker.c` both have a sum of polynomials is the point, not a defect, and the same goes for the reader: `checker.c` has its own and does not use `parser.c`. A review must not "remove the duplication" by moving code from one to the other or into a shared file.
- **One direction only.** `main.c` may include `checker.c` (so the project stays a single compiler command) and call only its entry function, the one that receives the text of a certificate and a work budget, and answers. The budget is the only thing the caller can set: it says how much the checker is willing to compute when checking a model again, never what it accepts; when the budget runs out the answer is "cannot check it". `checker.c` knows nothing of `main.c`, nor of `parser.c`, `output.c` or `plot.c`. Its names carry the prefix `ck_`, so as not to clash with the program's.
- **Small.** Only what is needed to check enters the checker, never what is needed to search. No heuristics, no attempts: if accepting a certificate would require a search, it is the certificate that must carry the result of the search with it. The exception is what is decided by a finite and complete computation, which the checker can do by itself: a statement about sets by trying every region empty or not, a polynomial that does not vanish by trying the integers up to the root bound. Why the computation is complete must be written in a teacher comment.
- **Never weaken it to let a certificate through.** If the checker rejects the certificate of a proof, the engine is fixed, or the certificate is enriched. A new rule enters the checker only with its mathematical justification written in a teacher comment, and with tests showing that wrong certificates are still rejected.
- **Three answers.** The checker answers "accepted", "rejected" (a check failed) or "cannot check it" (the certificate uses something it does not know, the numbers are too large, or the work budget ran out). The third is not a yes.
- **What it certifies must be stated.** The design comment of `checker.c` states precisely the theorem that an accepted certificate proves, including the hypotheses (for example "where both sides are defined"). The engine must not present as certified more than that.

## Plot rule: `plot.c`, a small matplotlib in C

When the engine solves an exercise in one real variable, the program also draws its **plot**, and does so with its own code: `plot.c` is a minimal rewrite, in C, of the part of matplotlib needed here. Neither matplotlib, nor Python, nor any other library is used.

- **Independent and without dependencies.** `plot.c` uses only the C standard library, without `math.h` (so `-lm` is never needed), and compiles on its own: its test (chapter 26 of `tests/all_tests.c`) compiles with it alone, without `main.c` and with `-Wall -Wextra -Werror`, precisely to guarantee this. It includes nothing of the program and does not know what a statement is.
- **It writes the PDF by itself.** A figure becomes a page of a vector PDF, written byte by byte: objects, drawing streams, cross-reference table. Only the standard PDF fonts, which need not be embedded. No compression, no date: the same calls give the same file, byte for byte, and the tests check it.
- **The interface follows matplotlib**, with the prefix `pl_`: a figure, its panels, and on each panel lines (`pl_plot`), straight lines (`pl_axhline`, `pl_axvline`), bands (`pl_axvspan`), filled and hollow points (`pl_marker`), legend, ticks and titles; `pl_pdf_savefig` adds the page. Whoever knows matplotlib must recognize it. A function is added only when a plot of the program needs it.
- **The plot contains no mathematics of the domain.** What to draw is decided by the engine, in `main.c`: `plot.c` receives numbers, colors and labels.
- **What the plot of an exercise shows.** One panel for each comparison of the condition, with the curves of the two sides; bands where that comparison **holds**; a dashed line where a side is not defined (the **domain**); at the bottom the number line with the **solution set** of the whole condition, with the endpoints filled if included and hollow if excluded, and the critical points on the ticks.
- **The plot illustrates, it does not prove.** Bands, excluded points and endpoints come from the sign table, that is from exact computations already checked; in the plot floating-point numbers only serve to trace the curves and never decide anything. If a row of the table was not confirmed by the independent check, no plot is made.
- **The PDFs of the plots are results, not sources**: they stay next to the document that includes them, never in the repository.

## Solving rule: a solution is a result to be checked again

The program does not merely confirm the result printed in a book: it **solves**. A statement of the form `\{x \in \mathbb{R} \mid condition\}` asks for the solution set, and the verdict is `SOLVED`, with the solutions written as books write them (`x < -3 \lor x \ge 2`). The same holds for `\{x \in \mathbb{Z} \mid condition\}` with a condition made of congruences, whose solutions are residue classes (`x \equiv 16 \pmod{36}`): there the general method is to try every remainder, and the rules below apply in the same way. With a parameter, `\forall a \in \mathbb{R}\ \{x \in \mathbb{R} \mid condition\}`, the solutions are a list of cases on the parameter, and what is written must be read back in every case.

- **With the general method.** The solutions are read from the sign table, the same method that decides the statements `\forall x \in \mathbb{R}\ (\ldots)`. No solving formula for one type of exercise, no case recognized by its shape.
- **What is delivered is read back.** The written solutions are read back by the program's reader and compared with the table in every rational row: a `<` instead of a `\le` is an error just like a wrong proof. The solutions of a periodic condition, written with an integer `k` (`x = \frac{\pi}{6} + 2k\pi`), are read back as "there is an integer `k`" and compared with the condition at many values and at the written endpoints. Where reading back is not possible (a root that cannot be written with radicals) the verdict says so.
- **Wrong solutions in the tests.** For each type of exercise solved, `tests/` contains the statements `\forall x\ (\text{condition} \iff \text{solutions})` with the right solutions, which must be proved, and those with solutions slightly wrong (an endpoint moved, an endpoint included instead of excluded, a piece forgotten), which must be declared false.
- **The books' results are data.** Exercises with a printed result enter the tests as statements; if the program and the book disagree, who is right is settled with a third computation, and the engine is not changed to make a result come out.

## Programs rule: `cs.c` proves through Quaerens Math and runs to refute

Quaerens CS decides Hoare triples, `\{P\}\ C\ \{Q\}` (partial correctness) and `[P]\ C\ [Q]` (total correctness), about programs written in its own language: assignments, sequences, `\mathbf{if}`, `\mathbf{while}` with invariant and measure, `\mathbf{assert}` and `\mathbf{assume}`, over integer letters. The notation is specified in `INSTRUCTION.md`.

- **Its own language, no real one.** The language does not depend on C or on any other programming language or compiler, like the mathematics of the books. A new construct enters the language in `cs.c` and `INSTRUCTION.md` together, with tests.
- **It proves nothing by itself.** The verification conditions are computed from the program (Nipkow–Klein, *Concrete Semantics*, 12.4) and each one is proved by `prove()` as a statement of Quaerens Math. `PROVED` requires that every condition has a certificate accepted by `checker.c`; a condition proved without a certificate leaves the triple `NOT PROVED`. If a missing proof rule is needed, it goes in `main.c`, as a general rule of arithmetic, never as a rule about programs.
- **Every written condition is read back.** The text given to Quaerens Math is read again by the reader of `cs.c` and compared with the computed condition: a forgotten bracket would prove another statement.
- **`FALSE` only with a run.** A triple is false only with an input from which the exact execution (the integers of `core.c`) really ends with the postcondition false, an assertion failing or a letter leaving its set. The input is written in the verdict and can be run again. A false condition is not enough: it may say that the invariant is wrong, not the program; and a run that exceeds its step bound proves nothing, since it might end later.
- **Runs check the proofs.** The programs are also run on a window of small inputs: if every condition is certified but a run breaks the promise, one of the two parts is wrong, the verdict is `NOT PROVED` and the step counts as unjustified.
- **Tests.** For each construct, `tests/all.tex` contains valid triples that must be proved, false triples that must be refuted by a run, and wrong annotations (an invariant too weak, a measure that does not decrease) that must stay `NOT PROVED`.

## Dependency rule: no external dependencies

**Do not introduce external dependencies** unless the user explicitly asks for them. This applies to third-party libraries, frameworks, additional build tools and code copied from other projects.

- Use only the C standard library (and, if necessary, the math library `-lm`).
- If you need a missing feature, write it in the file: a small version suited to the use case is worth more than a generic library.
- If you think a dependency is really necessary, **stop and ask the user**, explaining why, instead of adding it.
- Each engine must compile with a single compiler command: `cc -std=c11 -O2 -o mathresearcher main.c` (`main.c` includes `core.c`, `parser.c`, `output.c`, `plot.c` and `checker.c`) and `cc -std=c11 -O2 -o quaerens-cs cs.c` (`cs.c` includes `main.c`). The checker also compiles on its own, with `cc -std=c11 -O2 -o checker checker.c`.
- The LaTeX compiler, called by `output.c` to obtain the PDF of the final document, remains the only external thing the program relies on: without it, the `.tex` document is written anyway. Do not add others: the plots, in particular, are written by `plot.c`.

## Fuzz tools rule: `tools/fuzz/`, outside the program and the tests

`tools/fuzz/` contains Python scripts that generate random statements and certificates and compare the program's answers with an **independent oracle**: a second way of establishing the truth, written in the script, which never calls the program to decide.

- **They are neither program nor tests.** The project compiles and the tests run without Python. It is a declared exception to the "C only" rule, like the LaTeX compiler for the PDFs: do not add others without asking.
- **Python 3 standard library only.** No packages to install. They are run with `python3 -I`, and the usage is written at the top of each script.
- **Fuzzing finds, tests pin down.** An error found by a script becomes a test in `tests/all_tests.c`, with the statement or the certificate as data. A script does not replace a test.
- **When to use them.** After a change to the engine or to the checker, with new seeds. A `BUG` line means that the program proved a falsehood, or that the checker accepted a false certificate: it is the most serious case, and must be fixed before anything else. `SUSPECT` means that the oracle could not confirm within its window of numbers: it must be looked at by hand.
- **The oracle stays independent.** An oracle is not fixed by copying the engine's reasoning into it: if the two disagree, who is right is settled with a third computation.
- The files the scripts produce (statements, certificates, results) go in a work folder given as an argument, never inside the repository.

## Engine rule: always general-purpose, never hardcoded

The **engine** is everything that performs the **search**, the **computation** and the **production of the final result**. It must be **general-purpose**. It must never be hardcoded or specific to a problem, a theorem, a dataset or an example.

This holds for all three parts: the search does not follow fixed paths towards a known answer, the computation contains no formulas valid only for one case, and the final result is produced by the general method, never written by hand or prepackaged.

- The engine contains no knowledge of particular cases: no `if` on a known problem, no magic constants tied to an example, no shortcuts that work only for a specific input.
- Every problem enters the engine **as data** (input, definition, parameters), never as code in the engine. If supporting a new problem requires changing the engine, the abstraction is wrong: fix it.
- If a particular case needs logic of its own, keep it **outside the engine**, in a separate chapter of the file (for example "problems/examples"), which uses the engine through its general interface.
- Do not cheat on the tests: a result obtained because the engine "already knows" the answer is worthless. The engine must get there with the general method.
- When a specific solution looks more convenient, ask yourself which general rule produces it, and implement that. Document the choice in a design comment.
- In review, check explicitly that no specific detail has leaked into the engine.

## Rule on requested text files: always `.tex`

When the user asks for a text file (for example "make me a `.txt` of X of type Y" to put in `tests/`), the agent **does not produce a `.txt`: it produces LaTeX**. `.txt` files no longer exist in the project. If they are data for the tests, they become a block of `tests/all.tex`.

- A block of `tests/all.tex` opens with the line `% FILE: <name>`, stands in the `\section` of its domain and has a `\subsection` with the title, a short introduction (what it is for, what it puts to the test in the engine, what result its test prints) and a `\begin{enumerate}` with one `\item` per element, the formula in `$\displaystyle ...$`, in the formal notation of `INSTRUCTION.md` (see the input rule).
- Outside the list no `\item` may appear: the program's reader takes as a statement everything that follows an `\item`. A block of the body does not contain `\end{document}` either, which would close the document halfway. Data that are not exercises (a reference document, a long certificate) stay at the bottom, after `\end{document}`, where LaTeX does not read, preserved byte for byte.
- Before adding a block, read a block already present in the same domain and follow the same structure.
- Mathematics is always in LaTeX syntax, never in Unicode or ASCII art. No non-standard packages.
- A file requested outside the tests is a complete `article` document with `amsmath`/`amssymb`, a title, a short introduction and the same list.
- If the program itself produces output documents (for example the final result), it uses the same `.tex` convention, writing them with the C standard library only: that is the job of `output.c`. Plots are not text: they are pages of a PDF written by `plot.c`, which the `.tex` document includes.
- Certificates (option `--certificates`) are not documents: they are data for `checker`, in its notation, and stand in a `.cert` file. In the tests, certificates are written inside the checker tests (chapter 25 of `tests/all_tests.c`); one too long for a string is a block at the bottom of `tests/all.tex`, after `\end{document}`, where LaTeX does not read.

## Test rule: in `tests/`, two files only

`tests/` contains two files: `all_tests.c`, with all the tests, and `all.tex`, with all the data the tests read. The agent writes the tests there, never next to the main source and never inside a `.c` file of the program, and adds no other files to `tests/`.

- The program stays in its seven files; the source-file rule applies to the program's code, not to the tests.
- `all_tests.c` reads like a book, like the program's files: one chapter per domain, and in the chapter one paragraph per test, a function `static int test_<name>(void)` that returns 0 if the test succeeded. A test stands in the chapter of the domain to which the problem it checks belongs, not in a generic container. If a new domain is needed, a chapter and a `\section` of `all.tex` are added.
- The tests of the engine itself (search, computation, production of the result) stand in the engine's chapter, and check the general behavior without referring to a specific problem.
- `all.tex` is a LaTeX document: one `\section` per domain and one block for each data set (see the rule on text files). A test reads a block by name with `read_domain_file()`; when it must give the program the name of a file, it writes it with `place_data()` in the temporary folder where it runs.
- The file compiles in four ways (see the comment at its top): with the engine, and with `checker.c` alone (`-DCHECKER_ALONE`), `plot.c` alone (`-DPLOT_ALONE`) or `core.c` alone (`-DCORE_ALONE`). The command to give is one, from the main folder: `cc -std=c11 -O2 -Wall -Wextra -Werror -o /tmp/all_tests tests/all_tests.c && /tmp/all_tests`. The other three compilations are done by the launcher; with names (`limits/test_limits`) it runs only those tests, with `--list` it lists them.
- The tests of `plot.c` (chapter 26) check the structure of the PDFs written (every reference points to the right object, the stream lengths are true), that the same calls give the same file, and that each primitive leaves the expected drawing in the file.
- The checker tests (chapter 25) use only `checker.c`: right certificates that must be accepted and, above all, wrong certificates that must be rejected (an altered step, a changed number, a statement different from the one proved).
- A new test must also be added to the `tests[]` table (chapter 28), with the part in which it compiles. All the tests are in the same file to compile, so a name defined at file level in one test cannot be defined in another too: functions shared by several tests stand once in chapters 2 and 3, and a name specific to a test that another uses for something else carries the test's prefix (`limit_check_requests`). The macros of a test hold only in its paragraph: at the end come their `#undef`s.
- The tests introduce no external dependencies: no test framework, only standard C (simple assertions and a non-zero exit code on failure). The launcher and `place_data()` use POSIX (`fork`, `waitpid`, `mkdir`, `chdir`), and only they do.
- Particular cases live in the tests, as data given to the engine. They are never copied into the engine to make a test pass.
- Anti-regression tests against false proofs are needed too (see the correctness rule), always in the right domain.
- When you fix a bug, add a test that reproduces it. In the final review run them all again to rule out regressions.

## Correctness rule: the engine must never prove a falsehood

**Every time** you work on the engine, or run the engine on a statement, you must make sure that **it is not proving something false**. A "proof" of a false statement is the worst possible bug, worse than a crash: the engine must prefer not answering to answering wrongly.

- **Independent check of the result:** every proof produced must be checked with a method different from the one that generated it (for example a step-by-step check of each deduction, or a numerical or exhaustive check on small cases). An unchecked result is not a result.
- **Certificate:** where the certificate language covers the statement, the verdict "proved" requires that `checker.c` has accepted the certificate. A rejected certificate is an engine error: the verdict becomes "not proved", and the statement becomes a test. Where the language does not reach, the verdict must say that the certificate is missing.
- **Tests on false statements:** `tests/` must contain **false** statements (known counterexamples, formulas with a wrong coefficient, inequalities that hold only for some `n`). The engine must reject them or report that it cannot prove them, never "prove" them.
- **Anti-regression tests:** besides the generic false statements, `tests/` must contain anti-regression tests that prevent the engine from being pushed, by a future change, into proving something false. Every time the engine proves (or risks proving) a falsehood, the statement that caused it becomes a permanent test that must stay rejected. These tests are neither deleted nor weakened to let a change through: if they fail, the engine is fixed.
- **Every step must be justified:** the engine applies only valid deduction rules and declares the hypotheses used. No tacit steps, no undeclared assumptions, no divisions by zero or ignored domains.
- **When in doubt, fail honestly:** if the engine cannot prove a statement, it returns "not proved", not a positive outcome and not an attempt passed off as a proof.
- **Floating-point numbers never decide on their own.** In the engine they appear only as endpoints of intervals widened outwards at each operation (chapter 24 of `main.c`), which surely contain the true number: a sign or an order is derived from an interval only when it is certain, otherwise the answer is "don't know". They serve to order numbers such as `\ln 3` and `\frac{\pi}{6}` and to check the rows of a table again; they never prove an equality. A comparison between two `double`s to decide something is an error.
- **After every change to the engine:** run all the tests again, false statements included, and check that none has become "proved". A simplification or an optimization that lets a falsehood through is a regression.
- **Report honestly:** when reporting the result of a task, say clearly what was checked and how, and what was not.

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
- **No regressions**: every simplification or refactoring must preserve the existing behavior. After changing, recompile (without warnings) and run the available tests or examples again, and compare the results with those from before.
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

- Is the project still made of its seven files (`main.c`, `cs.c`, `core.c`, `parser.c`, `output.c`, `plot.c`, `checker.c`), everything in the right file, with no external dependencies that were not asked for?
- Do `checker.c`, `plot.c` and `core.c` compile on their own and use nothing of the rest of the program? Has `checker.c` not been weakened to let a certificate through?
- Have the written solutions been read back, and are the tests with wrong solutions still rejected? Do the plots show only what the sign table established?
- Is the engine still general-purpose, with nothing hardcoded or specific to a problem?
- Are the new or updated tests in `tests/all_tests.c`, their data in `tests/all.tex`, and do they all pass? Does `tests/` still contain only these two files?
- Does the engine prove nothing false? Results checked independently and tests on false statements all rejected?
- Is every new exercise written in the formal notation of `INSTRUCTION.md`, with no prose?
- Did I do the review: needless complexity removed, abstractions improved, no regressions or sub-optimizations?
- Are the design comment and the table of contents up to date?
- Comments in Italian, and everything else (tests, messages, documentation) in English?
- If there is a commit: message in English, one completed goal per commit?
- Does every new function have its function comment?
- Does every new `struct` say which abstraction it serves and what it refers to?
- Does every non-obvious choice have its why comment? Does every non-trivial mathematical concept have its teacher comment?
- No trivial comments, no commented-out code, no unexplained TODOs?
