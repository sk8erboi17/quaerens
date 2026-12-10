---
name: testing
description: Test in the real target environment: compilers and interpreters, browsers, iOS simulators, Unity, profilers; capture what is visual.
requires: xcrun, unity, valgrind, perf, hyperfine
apps: Google Chrome, Xcode
---
# Testing in the real environment

A result counts when it was observed where it will run. Choose the environment the user targets; if it is not installed, say so and test what can be tested.

## Programs
- Build with warnings on (`cc -std=c11 -Wall -Wextra -O2`, `go vet`, `cargo clippy`, `tsc --noEmit`); a warning is read, not ignored.
- Run the tests the project has (`make test`, `npm test`, `pytest`, `go test ./...`, `cargo test`); report counts and failures as printed.
- Sanitizers for C and C++: `-fsanitize=address,undefined -g`, then run the tests.
- Timing: `/usr/bin/time -l ./prog` (macOS) or `hyperfine 'cmd'`; compare by runs, not by one. Profiling on macOS: `xcrun xctrace record --template 'Time Profiler' --launch -- ./prog`, or `sample <pid> 5`. A measured speed is about the inputs measured; a complexity bound is formal work (quaerens).

## Web pages and web apps
- A local page: the design tools (`design_check`, `see_page`) render it in Chrome at real widths.
- A served app: start the server in the background, `curl -s -o /dev/null -w '%{http_code}' http://localhost:PORT/` until it answers, then `see_page` on the address. To keep a screenshot in the project (for critique's image): `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --hide-scrollbars --window-size=1280,800 --screenshot="$PWD/.q4/checks/home.png" http://localhost:PORT/`.
- Stop the server you started (`kill $(cat server.pid)`).

## iOS and macOS apps
- Simulators: `xcrun simctl list devices available`; `xcrun simctl boot "iPhone 17 Pro"`; build with `xcodebuild -scheme APP -destination 'platform=iOS Simulator,name=iPhone 17 Pro' build`; install and launch with `xcrun simctl install booted PATH.app` and `xcrun simctl launch booted BUNDLE_ID`.
- Screenshot: `xcrun simctl io booted screenshot .q4/checks/app.png`, then view_image and critique.
- Tests: `xcodebuild test -scheme APP -destination '...'`.
- Shut down what you booted: `xcrun simctl shutdown booted`.

## Unity
- The `unity` command drives the editors (`unity --help`, `unity build --help`); the editors themselves are in `/Applications/Unity/Hub/Editor/<version>/Unity.app/Contents/MacOS/Unity`.
- Batch mode, no window: `Unity -batchmode -nographics -projectPath P -runTests -testPlatform EditMode -testResults results.xml -logFile -` (then read results.xml); a build: `-executeMethod BuildScript.Build -quit`.
- A frame of the game for the visual check: a small editor script that renders a camera to a RenderTexture and writes a PNG, run with `-executeMethod`; then view_image and critique.

## What is visual is looked at
Any screen, frame or render is captured to a PNG inside the project (`.q4/checks/` when it is only for the check), looked at with view_image, and judged with critique. Remove `.q4/checks/` at the end unless the user wants the captures.
