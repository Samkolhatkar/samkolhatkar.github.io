---
title: Learning Lean: A Week of Proofs, Programs, and Formalization
subtitle: Reflections from the LeanLang Summer School at IISc
date: 2026-12-31
lang: en
---

I first came across Lean through Kevin Buzzard’s writing around 2020. At the time, I was studying mathematics and just beginning my research journey in discrete geometry. I found the idea fascinating: take a proof, make its assumptions and intermediate steps precise, and have a computer check that the argument holds.

The LeanLang Summer School at IISc Bengaluru, held from July 6 to 10, 2026, finally gave me an opportunity to explore Lean hands-on. It was an introduction not just to writing formal proofs, but also to the connections among mathematical proof, functional programming, and program verification. Thank you to my manager, Shalini Tiwari, and to Marc Weeber for supporting my participation, and to Thomas Sutterlin for making this part of my learning at work.

Professor Siddhartha Gadgil led the introductory Lean sessions and exercises. Professor Ilya Sergey introduced approaches to verifying imperative programs and distributed systems using tools developed by his research group. Across the week, lectures and programming exercises brought us back to a practical question: what would it take to establish that a program does what we need it to do?

## What is LeanLang?

Lean is both a functional programming language and an interactive theorem prover. We can define a function, state a property it should satisfy, and construct a machine-checkable proof of that property in the same environment.

For example, we might define a function that joins two lists and prove that the length of the resulting list equals the sum of the lengths of the two input lists. Testing can check this for selected inputs. A proof can establish it for every input covered by the statement.

In the hands-on sessions, we used the LeanLangur teaching material to write programs and work through proofs. What stood out to me was Lean’s interactive proof state: as we work, it shows the assumptions available and the goal still to establish. Tactics such as `rw`, `simp`, `exact`, `cases`, and `induction` help us develop the argument.

This creates a different workflow from writing a proof on paper. Instead of developing the entire argument and checking it afterwards, we receive feedback as we go. Sometimes the next step needs a library result. Sometimes Lean needs help connecting expressions that look equivalent to us. Sometimes the difficulty reveals an assumption we had left implicit.

Formalization is not always a matter of translating an existing argument into another notation. It can change how clearly we understand the argument itself.

### Correctness starts with a specification

Deepak D’Souza’s session on Floyd-Hoare Style Program Verification introduced a framework for describing what an imperative program should do. A Hoare triple has the form `{P} C {Q}`: where `P` is a precondition, `C` is a program, and `Q` is a postcondition. For partial correctness, the claim is that if execution begins in a state satisfying `P` and terminates, the final state satisfies `Q`. Termination requires its own argument.

Loops bring in another important idea: an invariant, a property that holds before the loop and is preserved by each iteration. For a loop computing a sum, the invariant might relate the accumulator to the elements processed so far. Much like an induction hypothesis, it gives us a relationship we can carry from one step to the next.

Ilya Sergey’s sessions connected these foundations to tools for proving properties of imperative programs in Lean. Consider a program intended to sort a list. Proving that its output is sorted is not enough: we must also prove that the output contains the same elements, with the same multiplicities, as the input. Otherwise, a program that discards elements might satisfy the “sorted” requirement.

The lesson sounds simple, but it is easy to miss: before proving that a program is correct, we have to say precisely what correct means.

### Proving a property is not enough—it must be the right property

KC Sivaramakrishnan’s discussion of replicated data types provided another example.

Suppose two replicas of a counter both start at 10. Each independently increments its value to 11. If we naively merge them by taking the maximum, the result is 11, even though accounting for both increments would give 12.

The replicas agree, but the result does not reflect the operations we intended to preserve. Convergence alone is not a complete specification. Research on replicated data types must address what the merged state means, not only whether the replicas reach the same state.

The distributed-systems material also distinguished safety—something undesirable does not happen—from liveness—something desirable eventually happens. A system that never acts might avoid some failures while being entirely useless.

### Verification takes more than one form

KV Raghavan’s session introduced program analysis through sound approximations of behaviour. Instead of examining every possible execution, an analysis might track a range of possible values. That makes analysis tractable, though an approximation may sometimes warn about a behaviour that cannot actually occur.

Across the workshop, model checking, automated solvers, and interactive theorem proving appeared as complementary approaches. Counterexamples can expose mistakes; automation can handle suitable routine obligations; interactive proofs can address arguments that need more guidance.

The checking mechanism matters too. Accepting an external solver’s answer is different from checking a proof of that answer. “Verified” is therefore not a complete description. We should also ask: against which specification, under which assumptions, and using which mechanism?

## What I am taking forward

I do not think the lesson is to replace testing with proofs or to formalize everything. A more realistic starting point would be a small component with a clear, important property: preserving identifiers during a metadata transformation, enforcing prerequisites for a workflow transition, or constraining the actions available to an automated tool.

Each would still require careful modelling. A proof establishes the property we encoded; it does not automatically establish that the specification captures everything we care about.

For me, the workshop’s most useful outcome is a sharper set of questions:

- What exactly should be true?
- Which assumptions does that depend on?
- What must remain true as the computation proceeds?
- Are we checking examples or establishing a general result?
- Does that result address the actual requirement?

The workshop gave me a starting point for studying Theorem Proving in Lean (TPIL) and Functional Programming in Lean (FPIL) more closely. My next step is to work through proofs of simple mathematical statements, then try a small programming example with a clear specification.

Thank you to the instructors, organizers, and Emergence AI for the programme. The summer-school page includes videos and presentation materials for anyone interested in exploring further.

The workshop left me with both practical insights and broader questions about the future of mathematics. I’ll explore these in two follow-up posts. The first will be a personal reflection on learning Lean at a time when AI is changing mathematics, and what this might mean for mathematical research and scholarly publishing. In the second, I’ll take a more hands-on look at Lean, working through a small programming example, showing how we state and prove properties, and exploring the ecosystem that supports this work. I’ll also discuss how formal mathematics connects to practical software verification.

## References

- [LeanLang Summer School, July 2026](https://east.emergence.ai/summerschool-july2026.html)
- [Lean](https://lean-lang.org/)
- [Slides: Verifying replicated data types in Lean](https://east.emergence.ai/images/presentation/RDT_verification_lean_IISc.pdf)
- Reflections from fellow attendees:
    - [Pranav Ramesh, Day 1](https://pranavramesh2003.github.io/articles/LeanLang_Day1.html)
    - [Pranav Ramesh, Day 2](https://pranavramesh2003.github.io/articles/LeanLang_Day2.html)
    - [Pranav Ramesh, Days 3–5](https://pranavramesh2003.github.io/articles/LeanLang_Days3-5.html)
    - [LeanLang Summer School (Harisankar B)](https://methaphur.github.io/blogs/leanlang-summer-school/)

<small>Thank you to Springer Nature for supporting my learning and participation in the LeanLang Summer School.</small>