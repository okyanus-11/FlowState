# Maintainer: Okyanus Bora Sevik <okyanusbora11@gmail.com>
pkgname=flowstate-ai
pkgver=0.1.0
pkgrel=1
pkgdesc="Fully local AI coding workstation for Linux"
arch=('any')
url="https://github.com/okyanus-11/FlowState"
license=('MIT')
depends=(
  'python'
  'pyside6'
  'python-httpx'
  'python-platformdirs'
  'python-psutil'
)
makedepends=('git' 'python-build' 'python-installer' 'python-wheel' 'python-setuptools')
checkdepends=('python-pytest' 'python-pytest-qt')
source=("git+https://github.com/okyanus-11/FlowState.git#branch=main")
sha256sums=('SKIP')

pkgver() {
  cd FlowState
  printf '0.1.0.r%s.g%s' "$(git rev-list --count HEAD)" "$(git rev-parse --short HEAD)"
}

build() {
  cd FlowState
  python -m build --wheel --no-isolation
}

check() {
  cd FlowState
  QT_QPA_PLATFORM=offscreen python -m pytest
}

package() {
  cd FlowState
  python -m installer --destdir="$pkgdir" dist/*.whl
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
  install -Dm644 packaging/arch/flowstate.desktop \
    "$pkgdir/usr/share/applications/flowstate.desktop"
  install -Dm644 packaging/arch/flowstate.svg \
    "$pkgdir/usr/share/icons/hicolor/scalable/apps/flowstate.svg"
}
