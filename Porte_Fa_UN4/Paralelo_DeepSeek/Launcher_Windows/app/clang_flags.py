def options(K,P):
    return [
 'clang','--no-default-config','--target=x86_64-w64-windows-gnu','-std=c++20','-O1','-DNDEBUG','-DPS2_GPU','-w',
 '-nostdinc','-nostdinc++',
 '-isystem',K+'\\compiler\\lib\\libcxx\\include','-isystem',K+'\\compiler\\lib\\libcxxabi\\include',
 '-isystem',K+'\\compiler\\lib\\include','-isystem',K+'\\compiler\\lib\\libc\\include\\any-windows-any',
 '-isystem',K+'\\compiler\\lib\\libunwind\\include',
 '-D__MSVCRT_VERSION__=0xE00','-D_WIN32_WINNT=0x0a00','-D__CRT__NO_INLINE','-D_LIBCPP_ABI_VERSION=1',
 '-D_LIBCPP_ABI_NAMESPACE=__1','-D_LIBCPP_HAS_THREADS=1','-D_LIBCPP_HAS_MONOTONIC_CLOCK','-D_LIBCPP_HAS_TERMINAL',
 '-D_LIBCPP_HAS_MUSL_LIBC=0','-D_LIBCXXABI_DISABLE_VISIBILITY_ANNOTATIONS','-D_LIBCPP_DISABLE_VISIBILITY_ANNOTATIONS',
 '-D_LIBCPP_HAS_VENDOR_AVAILABILITY_ANNOTATIONS=0','-D_LIBCPP_HAS_FILESYSTEM=1','-D_LIBCPP_HAS_RANDOM_DEVICE',
 '-D_LIBCPP_HAS_LOCALIZATION','-D_LIBCPP_HAS_UNICODE','-D_LIBCPP_HAS_WIDE_CHARACTERS','-D_LIBCPP_HAS_NO_STD_MODULES',
 '-D_LIBCPP_PSTL_BACKEND_SERIAL','-D_LIBCPP_HARDENING_MODE=_LIBCPP_HARDENING_MODE_NONE',
 '-D_LIBCPP_ASSERTION_SEMANTIC_DEFAULT=_LIBCPP_ASSERTION_SEMANTIC_IGNORE',
 '-I',K+'\\motor\\include','-I',P+'\\generated']
