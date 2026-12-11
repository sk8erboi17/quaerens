# q4

q4 runs Qwen4-35B-A3B locally and gives Quaerens a conversational interface.
You can describe a math problem in plain language. The agent translates it into
formal LaTeX and asks Quaerens to prove a claim, find a counterexample, or solve an equation.
It can also check a program against its specification using Quaerens CS.
The agent shows the verdict from Quaerens alongside its own explanation.

## Use

From the repository root, build q4 and Quaerens, then start the agent with your GGUF model.
For a split model, pass the path to the first shard.

```sh
cd qwen4
make && make quaerens
./build/q4 -m /path/to/model.gguf --agent
```
