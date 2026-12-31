# Build the optimized dustblood binary
build:
    mkdir -p target
    blood build --release dustblood.main -o target/dustblood

# Run all unit tests
test:
    blood test

# Typecheck and lint all Blood sources
lint:
    blood check
    blood lint

# Run the differential oracle against Rust dust
oracle: build
    python3 tests/diff_oracle.py --phase all --candidate target/dustblood

# Build and install the global `dustb` CLI to ~/.local/bin/dustb
install: build
    install -Dm755 target/dustblood "$HOME/.local/bin/dustb"
