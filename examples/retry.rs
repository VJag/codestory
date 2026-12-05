use std::fs;
use std::path::Path;

pub struct RetryPolicy {
    pub max_attempts: u32,
    pub base_delay_ms: u64,
}

impl RetryPolicy {
    /// Compute capped exponential backoff in milliseconds.
    pub fn backoff_ms(&self, attempt: u32) -> u64 {
        let exp = attempt.min(6);
        let delay = self.base_delay_ms.saturating_mul(1u64 << exp);
        delay.min(30_000)
    }
}

pub fn write_atomic(target: &Path, payload: &[u8]) -> std::io::Result<()> {
    if payload.is_empty() {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "refusing to write empty payload",
        ));
    }
    let tmp = target.with_extension("tmp");
    fs::write(&tmp, payload)?;
    fs::rename(&tmp, target)?;
    Ok(())
}
