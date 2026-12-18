//! The target adjustments: five filters on the target, then a tilt. BEHAVIOUR.md section 6.

use serde::{Deserialize, Serialize};

use crate::filters::{filters_db, Filter};

/// The target adjustments as the app's settings hold them ("target_adjust"): gains in dB, frequencies in Hz, the
/// tilt in dB per octave. A gain of 0 leaves that part out.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct TargetAdjust {
    pub tilt: f64,
    pub bass_gain: f64,
    pub bass_freq: f64,
    pub bass_q: f64,
    pub halftilt_gain: f64,
    pub halftilt_freq: f64,
    pub ear_gain: f64,
    pub ear_freq: f64,
    pub ear_q: f64,
    pub treble_gain: f64,
    pub treble_freq: f64,
    pub treble_q: f64,
    pub air_gain: f64,
    pub air_freq: f64,
    pub air_q: f64,
}

impl Default for TargetAdjust {
    /// The app's defaults: no adjustment.
    fn default() -> Self {
        TargetAdjust {
            tilt: 0.0,
            bass_gain: 0.0,
            bass_freq: 105.0,
            bass_q: 0.707,
            halftilt_gain: 0.0,
            halftilt_freq: 630.0,
            ear_gain: 0.0,
            ear_freq: 3000.0,
            ear_q: 1.0,
            treble_gain: 0.0,
            treble_freq: 2500.0,
            treble_q: 0.42,
            air_gain: 0.0,
            air_freq: 10000.0,
            air_q: 0.707,
        }
    }
}

impl TargetAdjust {
    /// The five filters, in the order they are added.
    pub fn filters(&self) -> [Filter; 5] {
        [
            Filter::new("LSQ", self.bass_freq, self.bass_gain, self.bass_q),
            Filter::new("PK", self.ear_freq, self.ear_gain, self.ear_q),
            Filter::new("HSQ", self.treble_freq, self.treble_gain, self.treble_q),
            Filter::new("HSQ", self.halftilt_freq, self.halftilt_gain, 0.4),
            Filter::new("HSQ", self.air_freq, self.air_gain, self.air_q),
        ]
    }

    /// The target with the adjustments made.
    pub fn apply(&self, freqs: &[f64], target: &[f64], rate: f64) -> Vec<f64> {
        let db = filters_db(freqs, &self.filters(), rate);
        freqs.iter().zip(target).zip(db).map(|((f, v), g)| (v + g) + self.tilt * f.log2()).collect()
    }
}
