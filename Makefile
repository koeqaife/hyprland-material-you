# make && make check && sudo make install
CFLAGS ?= -O2
PYTHON ?= python
SHARE = $(DESTDIR)/usr/share
LIB = $(DESTDIR)/usr/lib

all:
	$(CC) $(CPPFLAGS) $(CFLAGS) -Wall -Wextra $(LDFLAGS) build/client.c -o build/plasmayouctl
	cd hypryou && $(PYTHON) utils_cy/setup.py build_ext --build-lib utils_cy --build-temp utils_cy/build
	rm -rf hypryou/utils_cy/build

check:
	for test in tests/test_*.py; do $(PYTHON) $$test || exit; done

install:
	install -d "$(LIB)/plasmayou" "$(SHARE)/plasmayou" "$(SHARE)/plasma/shells" "$(SHARE)/sddm/themes" \
		"$(LIB)/systemd/user/plasma-core.target.wants"
	cp -r --no-preserve=ownership hypryou/*.py hypryou/version.txt hypryou/src hypryou/utils hypryou/utils_cy \
		"$(LIB)/plasmayou"
	find "$(LIB)/plasmayou" -name '*.py[xi]' -delete -o -name '*.c' -delete -o -name setup.py -delete
	find "$(LIB)/plasmayou" -name __pycache__ -prune -exec rm -r {} +
	$(PYTHON) -O -m compileall -q -s "$(DESTDIR)" "$(LIB)/plasmayou"
	cp -r --no-preserve=ownership hypryou-assets/* "$(SHARE)/plasmayou"
	cp -rT --no-preserve=ownership shell "$(SHARE)/plasma/shells/io.github.speenotpee.plasmayou"
	cp -rT --no-preserve=ownership login "$(SHARE)/sddm/themes/plasmayou"
	install -d "$(SHARE)/kwin/effects"
	cp -rT --no-preserve=ownership slide "$(SHARE)/kwin/effects/plasmayou_slide"
	install -Dm644 -t "$(SHARE)/plasmayou/xdg" session/xdg/*
	install -Dm644 -t "$(SHARE)/plasmayou/xdg-normal" session/xdg-normal/*
	install -Dm644 -t "$(SHARE)/plasmayou" session/kglobalshortcutsrc
	install -Dm644 -t "$(SHARE)/fonts/plasmayou" assets/fonts/*.ttf
	install -Dm644 -t "$(SHARE)/licenses/plasmayou" LICENSE assets/fonts/OFL.txt assets/fonts/TRADEMARKS.md
	install -Dm644 -t "$(SHARE)/wayland-sessions" assets/plasmayou.desktop
	install -Dm755 -t "$(DESTDIR)/usr/bin" build/plasmayouctl session/plasmayou-session
	install -Dm755 -t "$(LIB)/plasmayou" session/swap-configs session/login-look session/keep-clipboard
	install -Dm644 -t "$(LIB)/systemd/user" session/*.service
	install -Dm644 -t "$(LIB)/systemd/system" session/system/*
	# they were hooked in there before, and with both kwin waits for every app at logout
	rm -f "$(LIB)"/systemd/user/plasma-workspace.target.wants/plasmayou*.service
	cd "$(LIB)/systemd/user/plasma-core.target.wants" && ln -sf ../plasmayou.service . && \
		for type in text image; do ln -sf ../plasmayou-cliphist@.service plasmayou-cliphist@$$type.service; done
	install -Dm644 session/env.sh "$(DESTDIR)/etc/xdg/plasma-workspace/env/plasmayou.sh"

.PHONY: all check install
