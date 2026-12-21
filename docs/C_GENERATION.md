# Code generation and formal verification

Code requests use the same local encoder and decoder as other requests.
No programming language templates or manual mapping from a requested
operation to a library call are installed. The [baseline](LANGUAGE.md)
records an unsuccessful C request. Treat generated source as unverified.

Quaerens CS separately verifies contracts in its own formal language.
A certificate binds a specific formal contract to its program. It
provides no proof about unrelated generated source, compilation,
intent recognition or the correctness of a translation.
