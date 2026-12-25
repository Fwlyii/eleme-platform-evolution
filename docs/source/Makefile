MAIN := tjumain
RESULT := ../软件工程中级实践-饿了吧平台演进实验报告.pdf
XELATEX ?= xelatex
FLAGS := -interaction=nonstopmode -halt-on-error -no-shell-escape
.PHONY: pdf clean
pdf:
	$(XELATEX) $(FLAGS) -no-pdf $(MAIN).tex
	$(XELATEX) $(FLAGS) -no-pdf $(MAIN).tex
	$(XELATEX) $(FLAGS) $(MAIN).tex
	cp $(MAIN).pdf "$(RESULT)"
clean:
	rm -f $(addprefix $(MAIN).,aux log out toc xdv pdf)
