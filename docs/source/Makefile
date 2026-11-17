MAIN := tjumain
BUILD_DIR := build
RESULT := ../软件工程中级实践-饿了吧平台演进实验报告.pdf
TECTONIC ?= tectonic

.PHONY: pdf clean

pdf:
	@mkdir -p $(BUILD_DIR)
	$(TECTONIC) -C -o $(BUILD_DIR) $(MAIN).tex
	cp $(BUILD_DIR)/$(MAIN).pdf "$(RESULT)"
	@echo "PDF: $(RESULT)"

clean:
	rm -rf $(BUILD_DIR) *.aux *.log *.out *.toc *.xdv $(MAIN).pdf
