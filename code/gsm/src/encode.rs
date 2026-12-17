//! GSM 03.38 default alphabet, single-part SMS (same tables as the former
//! `code/send_sms.py` and `crm/backend/app/core/gsm.py`).

use std::fmt;

/// Basic table, indexed by septet value. Index 0x1B is the escape and is never
/// accepted as a message character.
const BASIC: [char; 128] = [
    '@', '£', '$', '¥', 'è', 'é', 'ù', 'ì', 'ò', 'Ç', '\n', 'Ø', 'ø', '\r', 'Å', 'å', //
    'Δ', '_', 'Φ', 'Γ', 'Λ', 'Ω', 'Π', 'Ψ', 'Σ', 'Θ', 'Ξ', '\x1b', 'Æ', 'æ', 'ß', 'É', //
    ' ', '!', '"', '#', '¤', '%', '&', '\'', '(', ')', '*', '+', ',', '-', '.', '/', //
    '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':', ';', '<', '=', '>', '?', //
    '¡', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', //
    'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z', 'Ä', 'Ö', 'Ñ', 'Ü', '§', //
    '¿', 'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', //
    'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z', 'ä', 'ö', 'ñ', 'ü', 'à', //
];

const EXTENSION: [(char, u8); 10] = [
    ('\x0c', 0x0A),
    ('^', 0x14),
    ('{', 0x28),
    ('}', 0x29),
    ('\\', 0x2F),
    ('[', 0x3C),
    ('~', 0x3D),
    (']', 0x3E),
    ('|', 0x40),
    ('€', 0x65),
];

pub const MAX_SEPTETS: usize = 160;

/// A message or recipient rejected before anything is sent to the modem.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Rejected(pub String);

impl fmt::Display for Rejected {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl std::error::Error for Rejected {}

/// Encode text as GSM 03.38 septet values, one byte each (text mode with
/// `AT+CSCS="GSM"`), extension characters as `0x1B` + code.
pub fn encode(message: &str) -> Result<Vec<u8>, Rejected> {
    let mut out = Vec::with_capacity(message.len());
    for ch in message.chars() {
        if let Some(&(_, code)) = EXTENSION.iter().find(|(c, _)| *c == ch) {
            out.extend([0x1B, code]);
        } else if let Some(index) = (ch != '\x1b')
            .then(|| BASIC.iter().position(|&c| c == ch))
            .flatten()
        {
            out.push(index as u8);
        } else {
            return Err(Rejected(format!(
                "Character {ch:?} is not in the GSM 03.38 alphabet."
            )));
        }
    }
    if out.is_empty() {
        return Err(Rejected("Message must not be empty.".into()));
    }
    if out.len() > MAX_SEPTETS {
        return Err(Rejected(
            "Message exceeds the 160-septet single-part SMS limit.".into(),
        ));
    }
    Ok(out)
}

/// 7–15 digits with an optional leading `+`.
pub fn validate_recipient(to: &str) -> Result<(), Rejected> {
    let digits = to.strip_prefix('+').unwrap_or(to);
    if (7..=15).contains(&digits.len()) && digits.bytes().all(|b| b.is_ascii_digit()) {
        Ok(())
    } else {
        Err(Rejected(
            "Recipient must contain 7-15 digits, optionally prefixed with '+'.".into(),
        ))
    }
}

/// Mask a phone number for logs, keeping the last four digits
/// (same rule as `crm/iot/hub_agent/sms.py::mask`).
pub fn mask(phone: &str) -> String {
    let digits: String = phone.chars().filter(char::is_ascii_digit).collect();
    let keep = digits.len().min(4);
    let mut out = String::new();
    if phone.starts_with('+') {
        out.push('+');
    }
    out.push_str(&"*".repeat(digits.len() - keep));
    out.push_str(&digits[digits.len() - keep..]);
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn basic_and_extension() {
        assert_eq!(encode("@A").unwrap(), vec![0x00, 0x41]);
        assert_eq!(encode("€[").unwrap(), vec![0x1B, 0x65, 0x1B, 0x3C]);
        assert_eq!(encode("ü").unwrap(), vec![0x7E]);
    }

    #[test]
    fn rejects() {
        assert!(encode("").is_err());
        assert!(encode("\x1b").is_err());
        assert!(encode("नमस्ते").is_err());
        assert!(encode(&"a".repeat(161)).is_err());
        assert!(encode(&"a".repeat(160)).is_ok());
        assert!(encode(&"€".repeat(81)).is_err());
    }

    #[test]
    fn recipients() {
        assert!(validate_recipient("+911234567890").is_ok());
        assert!(validate_recipient("1234567").is_ok());
        assert!(validate_recipient("123456").is_err());
        assert!(validate_recipient("+12 345678").is_err());
        assert!(validate_recipient("1234567890123456").is_err());
    }

    #[test]
    fn masking() {
        assert_eq!(mask("+911234560001"), "+********0001");
        assert_eq!(mask("12"), "12");
    }
}
