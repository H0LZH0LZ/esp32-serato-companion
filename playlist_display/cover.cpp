#include "cover.h"
#include <string.h>
#include <memory>
#include "canvas.h"
#include "tjpgd.h"

namespace sc {
namespace {

struct Job { const uint8_t* data; size_t left; uint16_t* out; int dx, dy; };

uint32_t read(void* device, uint8_t* to, uint32_t n) {
  Job& j = *static_cast<Job*>(device);
  if (n > j.left) n = uint32_t(j.left);
  if (to) memcpy(to, j.data, n);
  j.data += n;
  j.left -= n;
  return n;
}

uint32_t write(void* device, void* pixels, JRECT* r) {
  Job& j = *static_cast<Job*>(device);
  const uint8_t* p = static_cast<const uint8_t*>(pixels);
  for (int y = int(r->top); y <= int(r->bottom); y++) for (int x = int(r->left); x <= int(r->right); x++, p += 3) {
    const int a = x + j.dx, b = y + j.dy;
    if (a >= 0 && b >= 0 && a < COVER_SIZE && b < COVER_SIZE) j.out[b * COVER_SIZE + a] = packDither(a, b, p[0], p[1], p[2]);
  }
  return 1;
}

}  // namespace

bool decodeCover(const uint8_t* jpeg, size_t size, uint16_t* out) {
  constexpr size_t POOL = 4096;
  std::unique_ptr<uint32_t[]> pool(new uint32_t[POOL / 4]);
  Job job = {jpeg, size, out, 0, 0};
  ScJdec d;
  memset(&d, 0, sizeof(d));
  if (sc_jd_prepare(&d, read, pool.get(), POOL, &job) != JDR_OK) return false;
  if (!d.width || !d.height || d.width > COVER_SIZE || d.height > COVER_SIZE) return false;
  memset(out, 0, COVER_SIZE * COVER_SIZE * 2);
  job.dx = (COVER_SIZE - d.width) / 2;
  job.dy = (COVER_SIZE - d.height) / 2;
  return sc_jd_decomp(&d, write, 0) == JDR_OK;
}

}  // namespace sc
