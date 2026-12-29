Agent Pitch - standalone

Start the program "agentpitch" in this folder (Windows: agentpitch.exe). Your browser opens with the game.
Close the window or press Ctrl+C to stop it. Keep the program and the folder "_internal" together.

Teams, tactics and matches are kept in the folder AgentPitch in your home folder, also when you update the program.

The first start
  macOS    For Macs with Apple silicon. The program is not signed. In a terminal, in this folder:   xattr -dr com.apple.quarantine .
           Then start it with   ./agentpitch
  Windows  "Windows protected your PC": click "More info", then "Run anyway".
  Linux    ./agentpitch      (needs glibc 2.35 or newer: Ubuntu 22.04, Debian 12, Fedora 36)

Nothing else is needed, no Python and no internet. Two things are the exception:
  - Tactics written by a model need an API key and the internet, or a model on your computer.
  - Strategies in Rust need the Rust compiler (https://rustup.rs) with   rustup target add wasm32-wasip1

Settings, if you need them: AGENTPITCH_DATA (another data folder), AGENTPITCH_PORT (another port, default 8765),
AGENTPITCH_NO_BROWSER=1. With arguments the program is the agent-pitch command:   agentpitch run --help
