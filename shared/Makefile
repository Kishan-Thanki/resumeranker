BUF ?= buf

.PHONY: format format-check lint build generate breaking check

format:
	$(BUF) format -w proto

format-check:
	$(BUF) format --diff --exit-code proto

lint:
	$(BUF) lint

build:
	$(BUF) build

generate:
	$(BUF) generate

breaking:
	$(BUF) breaking --against '../.git#branch=main,subdir=shared/proto'

check: format-check lint build
