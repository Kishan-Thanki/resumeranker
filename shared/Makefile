BUF ?= buf

.PHONY: format format-check lint build generate verify-generated breaking check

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

verify-generated: check
	@set -eu; \
	tmp_dir=$$(mktemp -d); \
	trap 'rm -rf "$$tmp_dir"' EXIT; \
	mkdir -p "$$tmp_dir/shared" "$$tmp_dir/screening/src" "$$tmp_dir/dashboard/src"; \
	cp -R proto "$$tmp_dir/shared/"; \
	cp buf.yaml buf.gen.yaml "$$tmp_dir/shared/"; \
	(cd "$$tmp_dir/shared" && $(BUF) generate); \
	echo "Checking Screening generated code..."; \
	diff -ru "$$tmp_dir/screening/src/resumeranker" ../screening/src/resumeranker; \
	echo "Checking Dashboard generated code..."; \
	diff -ru "$$tmp_dir/dashboard/src/resumeranker" ../dashboard/src/resumeranker; \
	echo "Generated Protobuf code is up to date."

breaking:
	$(BUF) breaking --against '../.git#branch=main,subdir=shared/proto'

check: format-check lint build
