PYTHON ?= python3
CXX ?= c++
LANES ?= 16
.PHONY: test vectors host-test

test:
	$(PYTHON) -m unittest discover -s tests -v
	@for p in 4 8 16 32; do $(MAKE) host-test LANES=$$p || exit $$?; done

vectors:
	$(PYTHON) -m scripts.generate_vectors --lanes $(LANES) --output build/p$(LANES)/vectors.txt

host-test: vectors
	$(CXX) -std=c++14 -Wall -Wextra -Werror -O2 -DSCE_LANES=$(LANES) hardware/sce_dot.cpp hardware/test_sce.cpp -o build/p$(LANES)/test_sce
	build/p$(LANES)/test_sce build/p$(LANES)/vectors.txt
