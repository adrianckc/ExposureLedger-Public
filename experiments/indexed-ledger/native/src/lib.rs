//! Bounded interval membership; no evidence data crosses FFI.
//! SAFETY: Callers must provide aligned, initialized input and writable output buffers
//! of the specified lengths, non-overlapping, for the duration of the call.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn exposure_masks(
    times: *const i64, n: usize, starts: *const i64, ends: *const i64,
    k: usize, out: *mut u64, out_len: usize,
) -> i32 {
    if n > 5000 || k > 160 || out_len != n * 3
        || times.is_null() || starts.is_null() || ends.is_null() || out.is_null() {return 1;}
    // SAFETY: caller contract above. Max output is 15,000 u64 words.
    let (times, starts, ends, out) = unsafe {
        (std::slice::from_raw_parts(times,n), std::slice::from_raw_parts(starts,k),
         std::slice::from_raw_parts(ends,k), std::slice::from_raw_parts_mut(out,out_len))
    };
    for (i, &time) in times.iter().enumerate() {
        let mut bits = [0u64; 3];
        for j in 0..k {
            if starts[j] <= time && time < ends[j] { bits[j / 64] |= 1u64 << (j % 64); }
        }
        out[i*3..i*3+3].copy_from_slice(&bits);
    }
    0
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn edges_and_word_boundaries() {
        let times = [-1, 0, 1, 2];
        let starts = [0;160]; let ends = [2;160]; let mut out=[0;12];
        assert_eq!(unsafe{exposure_masks(times.as_ptr(),4,starts.as_ptr(),ends.as_ptr(),160,out.as_mut_ptr(),12)},0);
        assert_eq!(out,[0,0,0,u64::MAX,u64::MAX,0xffff_ffff,u64::MAX,u64::MAX,0xffff_ffff,0,0,0]);
        assert_eq!(unsafe{exposure_masks(times.as_ptr(),4,starts.as_ptr(),ends.as_ptr(),161,out.as_mut_ptr(),12)},1);
    }
}

