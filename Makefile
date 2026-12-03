# Targets without arguments only. Anything with options: `uv run bayline <cmd> --help`.
WORLD_IMAGE ?= bayline-world:1.0
.PHONY: test lgate image build gate criteria status

test:
	uv run pytest -q

lgate:
	uv run bayline lgate

image:
	docker build -q -f world/Dockerfile -t $(WORLD_IMAGE) .

build: image
	uv run bayline build --world-image $(WORLD_IMAGE)

gate: build
	uv run bayline gate -n 6

criteria status:
	uv run bayline criteria
