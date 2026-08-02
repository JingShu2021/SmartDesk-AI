# Security & MFA Handbook

**Department:** IT Support
**Audience:** All Employees
**Last Updated:** July 2026

---

## 1. Purpose

This handbook covers company security practices, including multi-factor authentication (MFA), phishing reporting, workstation security policy, and digital certificate authentication. It is intended to help employees recognize and respond to security issues correctly, and to know when a situation requires immediate escalation rather than routine troubleshooting.

For basic MFA enrollment and password reset steps, see the Account Management & Password Reset Guide (Sections 2–4). This handbook focuses on security-specific scenarios: phishing, policy enforcement, certificates, and incident response.

---

## 2. Multi-Factor Authentication (MFA) — Quick Reference

Full setup steps are in the Account Management & Password Reset Guide. Key points to know:

- MFA is **mandatory** on all company accounts, including VPN, email, and internal applications.
- Use an **authenticator app** (Google Authenticator, Microsoft Authenticator, or Duo Mobile) as your primary method — this is more secure than SMS, which can be intercepted via SIM-swap attacks.
- Save your **backup codes** the moment they're generated. Store them in a password manager or printed in a secure location — not in an unencrypted file on your desktop.
- Never approve an MFA push notification or read out a code unless you personally just initiated that login. See Section 4 for what to do if you receive an unexpected prompt.

---

## 3. MFA Setup for VPN and Legacy Systems

### 3.1 MFA for VPN Access

MFA is enforced automatically on every VPN connection attempt — no separate setup is required beyond the standard MFA enrollment in your account (Account Management & Password Reset Guide, Section 3). If VPN-specific MFA prompts are not arriving, follow the VPN Guide, Section 8.5.

### 3.2 MFA for Legacy Systems

Some older internal systems (e.g., legacy ERP terminals, on-premise applications) do not support modern authenticator app integration and instead require a **manual MFA token**.

1. Submit a ticket via the IT Service Portal labeled "Legacy System MFA Token Request" and specify the exact system name.
2. Once approved, IT will issue a physical hardware token (YubiKey) or a time-based token code sheet, depending on the system's requirements.
3. Hardware tokens must be collected in person from the IT desk (Building A, 2nd Floor) with photo ID.
4. Report a lost or stolen hardware token **immediately** to security@siliconvalleytech.co — do not wait for a routine ticket, as this is treated as a potential security exposure.

---

## 4. Recognizing and Reporting Phishing

### 4.1 Common Phishing Red Flags

- Urgent or threatening language ("your account will be locked in 24 hours")
- Requests to click a link and "verify" your password or MFA code
- Sender address that looks close to but not exactly a legitimate domain (e.g., `@siliconvalley-tech.co` instead of `@siliconvalleytech.co`)
- Unexpected attachments, especially `.zip`, `.exe`, or macro-enabled Office files
- Generic greetings ("Dear User") on messages claiming to be from your manager or a specific team

### 4.2 How to Report a Suspected Phishing Email

1. **Do not click any links or open any attachments** in the suspicious email.
2. **Do not reply** to the sender.
3. In Outlook or Gmail, use the **Report Phishing** button in the toolbar (look for the shield/flag icon). This automatically forwards the email with full headers to the Security team and removes it from your inbox.
4. If the **Report Phishing** button isn't available on your client, forward the email as an attachment (not inline) to `phishing@siliconvalleytech.co`.
5. If you already clicked a link or entered credentials before recognizing it as phishing, do not simply delete the email — proceed immediately to Section 4.3.

### 4.3 If You Clicked a Phishing Link or Entered Credentials

1. **Change your password immediately** at `myaccount.siliconvalleytech.co` (see Account Management & Password Reset Guide, Section 2).
2. **Do not wait for a ticket response before changing your password** — this step should happen first, immediately.
3. Report the incident to `security@siliconvalleytech.co` with the subject line "CONFIRMED CLICK – Phishing Incident," including the original email (forwarded as an attachment) and a brief description of what information, if any, was entered.
4. Disconnect your device from the network (turn off Wi-Fi or unplug the ethernet cable) if you suspect malware may have been downloaded, and contact IT Support immediately rather than continuing to use the device.
5. The Security team will contact you directly regarding any additional steps, such as device scanning or credential resets on affected systems.

### 4.4 If You're Unsure Whether Something Is Phishing

Forward it to `phishing@siliconvalleytech.co` for review before taking any action on it. When in doubt, always report — there is no penalty for reporting a legitimate email by mistake.

---

## 5. Workstation Security & Group Policy

### 5.1 What Group Policy Controls

Company-managed group policies automatically enforce settings such as screen lock timeout, disk encryption, restricted application installs, and firewall rules on all company devices. These are applied centrally and refresh periodically — they are **not meant to be changed manually** by end users.

### 5.2 If Security Settings Appear Inconsistent or Reset After Restart

1. Confirm your device has been connected to the company network or VPN recently — group policy updates require periodic check-ins, and prolonged offline periods can cause a device to fall out of sync.
2. Manually trigger a policy refresh:
   - Windows: Open Command Prompt as Administrator and run `gpupdate /force`, then restart.
   - Mac: Policies are managed via MDM profile sync; go to System Settings > Profiles and confirm your management profile shows "Verified," then restart.
3. Do not attempt to manually adjust security settings (firewall rules, application restrictions, encryption) yourself, even temporarily — this can trigger compliance alerts and may violate company security policy.
4. If settings continue to revert to default after a restart, or applications are not being restricted as expected, submit a ticket labeled "Group Policy Inconsistency" including your device name/asset tag and a description of which specific settings are affected.

### 5.3 Requesting an Exception to a Security Policy

If a security policy is blocking a legitimate business need (e.g., an application install required for your role):

1. Submit a ticket labeled "Security Policy Exception Request."
2. Include a business justification and your manager's email for approval.
3. Exceptions are reviewed by the Security team and are not guaranteed — some restrictions (e.g., disk encryption, MFA) cannot be exempted under any circumstances.

---

## 6. Digital Certificate Authentication Issues

Digital certificates are used to authenticate your device for VPN, Wi-Fi (SVT-Corp), and some internal applications.

1. If you're seeing a certificate error, first confirm your device's date and time are set to automatic/network time — certificate validation fails if the clock has drifted.
2. Check the certificate's expiration date:
   - Windows: Open `certmgr.msc`, navigate to Personal > Certificates, and check the "Expires On" column for your device certificate.
   - Mac: Open Keychain Access, select the "login" keychain, and locate your device certificate under the Certificates category.
3. If the certificate has expired or shows as invalid, it typically needs to be reissued centrally — this cannot be resolved by re-downloading or manually installing a certificate yourself.
4. Submit a ticket labeled "Digital Certificate Authentication Issue" including your device name/asset tag and which service is affected (VPN, Wi-Fi, or a specific application).

---

## 7. Biometric Authentication Issues

For devices using fingerprint or facial recognition login (Windows Hello, Touch ID):

1. Confirm biometric login is enabled in your device settings and hasn't been disabled by a recent OS update.
2. Re-enroll your biometric data: remove the existing fingerprint/face profile in Settings and add it again, ensuring the sensor is clean and your finger/face is positioned as prompted.
3. If biometric login fails consistently after re-enrollment, this may indicate a hardware sensor fault. Submit a ticket labeled "Biometric Authentication Hardware Issue" including your device name/asset tag.
4. Biometric login is a convenience feature only — your password and MFA remain required as fallback authentication and should never be disabled.

---

## 8. Security Incident Escalation — What Qualifies

Escalate immediately to `security@siliconvalleytech.co` (do not route through a standard ticket) for any of the following:

- You clicked a phishing link or entered credentials on a suspicious site
- You received an MFA push notification or code request you did not initiate
- You notice **unrecognized login activity**, sent emails you didn't write, or unexpected password change notifications
- A company device is **lost or stolen**
- You suspect **malware** on your device (unusual pop-ups, unexpected slowdowns paired with suspicious activity, antivirus alerts)
- You discover **sensitive company data** exposed somewhere it shouldn't be (e.g., a public folder, an external site)

**Security Incident Hotline (24/7): 1-800-555-0199**

Use the hotline for anything that requires an immediate response outside business hours — do not wait until the next business day to report an active security concern.

---

## 9. Security Best Practices

- Lock your screen (Windows key + L, or Control + Command + Q on Mac) whenever you step away from your desk, even briefly.
- Never share your password or MFA codes with anyone, including IT staff.
- Use only company-approved software; submit a request for new tools rather than installing unapproved applications (see the Software Access & Troubleshooting Guide).
- Avoid connecting to public Wi-Fi without VPN active.
- Report lost or stolen devices immediately — delays increase the risk of data exposure.
- Do not store company data on personal cloud storage or personal devices.

---

## 10. How to Submit a Ticket (Non-Urgent Security Requests)

For non-urgent security matters (policy exceptions, certificate issues, legacy MFA tokens, group policy inconsistencies):

1. Go to `itsupport.siliconvalleytech.co` and select **New Request > Report an Issue**.
2. Choose **Security** as the category.
3. Include:
   - A clear, specific subject line
   - Your device name/asset tag
   - Screenshots or exact error messages, if applicable
   - Steps you've already tried, referencing the relevant section of this handbook
4. Set the priority honestly:
   - **Low** – Minor inconvenience, no work impact
   - **Medium** – Inconvenient but workable
   - **High** – Blocking your work
   - **Urgent** – Do not use a standard ticket for active incidents; use the escalation path in Section 8 instead

---

*For active security incidents, use Section 8. For general questions about this handbook, contact IT Support at itsupport@siliconvalleytech.co.*
