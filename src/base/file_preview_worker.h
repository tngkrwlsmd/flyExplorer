#pragma once
// F03 one request per disposable helper process; not callable on WinUI STA.
// Read/write only anonymous inherited pipes. Never log or persist file bytes.
#ifndef FXFILE_PREVIEW_WORKER_H
#define FXFILE_PREVIEW_WORKER_H
#include <Windows.h>
#include "file_preview_worker_wire.h"

namespace fxfile::previewworker {
// Caller supervises process lifetime/kill-on-close Job and exact pipe limits.
// Returns zero when a complete validated response was emitted, not when a
// file preview succeeded. Nonzero means unusable/partial reply.
int runOne(HANDLE input,HANDLE output) noexcept;
} // namespace fxfile::previewworker
#endif
