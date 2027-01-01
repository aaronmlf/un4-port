#pragma once
// PAL ISO9660 overlay. The Studio maps modified directory records as well as
// payloads, so raw sector reads and path lookups see the same virtual disc.
#include <filesystem>
#include <fstream>
#include <memory>
#include <mutex>
#include <sstream>

namespace ps2::disc {
struct ModDisc {
    struct Part {
        std::uint64_t start, bytes, end;
        std::ifstream stream;
        bool logged = false;
    };
    std::vector<Part> parts;
    std::mutex lock;

    bool load(const char *path, std::uint64_t &size) {
        std::ifstream index(std::filesystem::u8path(path));
        std::uint64_t sector, length, last = 0;
        for (std::string line; std::getline(index, line);) {
            std::istringstream row(line);
            std::string file;
            if (!(row >> sector >> length) || row.get() != ' ' || !std::getline(row, file)
                || !length || length > UINT32_MAX || sector > UINT32_MAX) return false;
            const auto start = sector * kSector, end = start + (length + kSector - 1) / kSector * kSector;
            if (start < last || end / kSector > UINT32_MAX) return false;
            std::ifstream in(std::filesystem::u8path(file), std::ios::binary | std::ios::ate);
            if (!in || in.tellg() != static_cast<std::streamoff>(length)) return false;
            parts.push_back({start, length, end, std::move(in)});
            size = std::max(size, end);
            last = end;
        }
        if (!index.eof() || parts.empty()) return false;
        std::fprintf(stderr, "[mods] %zu intervalos montados\n", parts.size());
        return true;
    }

    std::size_t read(const Reader &base, std::uint64_t offset, void *buf, std::size_t size) {
        const std::lock_guard<std::mutex> guard(lock);
        auto *out = static_cast<char *>(buf);
        const auto end = offset + size;
        for (auto &part : parts) {
            if (part.end <= offset) continue;
            if (part.start >= end) break;
            if (offset < part.start) {
                const auto n = part.start - offset;
                if (base(offset, out, n) != n) return 0;
                offset += n;
                out += n;
            }
            const auto pos = offset - part.start;
            const auto n = std::min(end, part.end) - offset;
            const auto actual = pos < part.bytes ? std::min(n, part.bytes - pos) : 0;
            if (actual && !part.stream.seekg(pos).read(out, actual)) {
                std::fprintf(stderr, "[mods] falha no setor %llu\n", (unsigned long long)(offset/kSector));
                return 0;
            }
            if (!part.logged) {
                part.logged = true;
                std::fprintf(stderr, "[mods] leitura LBA %llu (%llu bytes)\n",
                             (unsigned long long)(part.start/kSector), (unsigned long long)part.bytes);
            }
            std::memset(out + actual, 0, n - actual);
            offset += n;
            out += n;
        }
        if (offset < end && base(offset, out, end - offset) != end - offset) return 0;
        return size;
    }
};
}
