/// # Safety
/// Pointers must be readable for n bytes for this call. Never retain them.
#[no_mangle]
pub unsafe extern "C" fn fs_delta(a:*const u8,b:*const u8,n:usize) -> u64 {
    if a.is_null() || b.is_null() || n as u64 > u64::MAX/255 || n > isize::MAX as usize {
        return u64::MAX;
    }
    let x=std::slice::from_raw_parts(a,n);
    let y=std::slice::from_raw_parts(b,n);
    x.iter().zip(y.iter()).map(|(u,v)| u.abs_diff(*v) as u64).sum()
}
