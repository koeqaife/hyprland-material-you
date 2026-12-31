# Maintainer: SpeeNotPee
# HyprYou, which this is a port of: koeqaife
pkgname=plasmayou-git
pkgver=0
pkgrel=1
pkgdesc="Material You desktop on KDE Plasma, a port of HyprYou"
arch=('x86_64' 'aarch64')
url="https://github.com/SpeeNotPee/PlasmaYou"
license=('GPL-3.0-only' 'OFL-1.1')
provides=('plasmayou')
conflicts=('plasmayou')
install=plasmayou.install
source=("plasmayou::git+$url.git")
sha256sums=('SKIP')

depends=(
  # plasma
  'plasma-workspace>=6.8'
  'plasma-desktop'
  'kwin'
  'powerdevil'
  'libkscreen'
  'kde-gtk-config'
  'xdg-desktop-portal-kde'
  'kdialog'
  'spectacle'
  'kwin-scripts-krohnkite'
  'kwin-effect-rounded-corners'

  # the shell
  'python'
  'python-gobject'
  'python-cairo'
  'python-pyvips'
  'python-materialyoucolor'
  'gtk4'
  'gtk4-layer-shell'
  'libastal-bluetooth-git'
  'libastal-wireplumber-git'
  'libnm'
  'networkmanager'
  'upower'
  'dart-sass'
  'cliphist'
  'wl-clipboard'
  'xdg-utils'
  'adw-gtk-theme'
  'ttf-material-symbols-variable'
)

optdepends=(
  'plasmayou-wallpaper-engine: animated wallpapers from Wallpaper Engine, see the README'
  'sddm: the login screen'
  'konsole: the terminal, unless you pick another one in the settings'
  'dolphin: the file manager, unless you pick another one in the settings'
  'kate: the editor, unless you pick another one in the settings'
)

makedepends=('cython' 'git' 'python-setuptools')

pkgver() {
  cd plasmayou
  git describe --long --tags --always | sed 's/^v//; s/-/./g'
}

build() {
  make -C plasmayou
}

check() {
  make -C plasmayou check
}

package() {
  make -C plasmayou DESTDIR="$pkgdir" install
}
