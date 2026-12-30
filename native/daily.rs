//! The FFI wrapper is the only unsafe boundary. No allocations or retained pointers.
#[repr(C)]
#[derive(Eq, Ord, PartialEq, PartialOrd)]
pub struct Point {
    cohort: u32,
    day: u32,
    views: u64,
}

fn score(rows: &[Point], output: &mut [u64]) -> i32 {
    for (i, row) in rows.iter().enumerate() {
        if !(1..=3_652_059).contains(&row.day) || row.views > (1u64 << 53) - 1 { return 1; }
        if i > 0 && row < &rows[i-1] { return 2; }
    }
    let mut history = [0u64; 12];
    let mut count = 0;
    let mut i = 0;
    while i < rows.len() {
        if i == 0 || rows[i-1].cohort != rows[i].cohort { count = 0; }
        let mut end = i+1;
        while end < rows.len() && rows[end].cohort == rows[i].cohort && rows[end].day == rows[i].day {
            end += 1;
        }
        let mut sorted = history;
        let q = if count >= 3 {
            sorted[..count].sort_unstable();
            sorted[count/2] + sorted[(count-1)/2]
        } else { 0 };
        for j in i..end {
            let flag = if count < 3 { 0 } else if q == 0 { 1 }
                       else if 4 * rows[j].views >= 3 * q { 3 } else { 2 };
            output[j] = (q << 2) | flag;
        }
        if count == history.len() {
            history.copy_within(1.., 0);
            count -= 1;
        }
        history[count] = rows[i+(end-i-1)/2].views + rows[i+(end-i)/2].views;
        count += 1;
        i = end;
    }
    0
}

/// # Safety
/// Both buffers must be valid, aligned, disjoint arrays of n elements for this call.
/// The input must be initialized and the output pre-initialized and exclusively borrowed.
#[no_mangle]
pub unsafe extern "C" fn fs_daily(p: *const Point, n: usize, out: *mut u64) -> i32 {
    if n == 0 { return 0; }
    if p.is_null() || out.is_null() || n > isize::MAX as usize / std::mem::size_of::<Point>() {
        return 3;
    }
    let rows = unsafe { std::slice::from_raw_parts(p, n) };
    let output = unsafe { std::slice::from_raw_parts_mut(out, n) };
    score(rows, output)
}
