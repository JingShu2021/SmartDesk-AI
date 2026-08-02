# Account Management & Password Reset Guide

**Department:** IT Support
**Audience:** All Employees
**Last Updated:** July 2026

---

## 1. Purpose

This guide covers how to reset your password, set up multi-factor authentication (MFA), and request access to shared folders and accounts. Following these steps resolves most account-related issues without needing to open a support ticket.

---

## 2. Resetting Your Email/Account Password

**If you know your current password and want to change it:**

1. Go to `myaccount.siliconvalleytech.co` and log in with your current credentials.
2. Select **Security > Change Password**.
3. Enter your current password, then your new password twice to confirm.
4. Passwords must be at least 12 characters and include one uppercase letter, one number, and one symbol.
5. Click **Save**. You'll be logged out of all devices and must sign back in with the new password.

**If you've forgotten your password and are locked out:**

1. Go to `myaccount.siliconvalleytech.co/reset` (do not attempt this from a locked device — use your phone or another computer).
2. Enter your company email address.
3. Choose your verification method: **SMS to registered phone**, **Backup email**, or **MFA authenticator app**.
4. Enter the verification code sent to you within 10 minutes (codes expire after that window).
5. Set a new password following the complexity rules in Step 4 above.
6. Log in with your new password. If your device was using cached credentials (e.g., Outlook, VPN client), you may need to re-enter the new password there separately.

**If none of your verification methods work:**

1. Submit a ticket labeled "Password Reset – Verification Failed."
2. You will be required to verify your identity via video call with IT Support or in person with photo ID, per company security policy. Self-service resets cannot be manually overridden without identity verification.

---

## 3. Setting Up Multi-Factor Authentication (MFA)

**Initial setup:**

1. Log into `myaccount.siliconvalleytech.co` and go to **Security > Multi-Factor Authentication**.
2. Click **Add Authentication Method**.
3. Choose your method:
   - **Authenticator App (recommended)** – Scan the QR code shown using Google Authenticator, Microsoft Authenticator, or Duo Mobile, then enter the 6-digit code generated to confirm.
   - **SMS** – Enter your mobile number and confirm via the text code sent to you.
4. Once confirmed, save your **backup codes** (shown once) in a secure location — you'll need these if you lose access to your primary MFA device.
5. Click **Finish Setup**.

**Adding a second device or backup method:**

1. Go to **Security > Multi-Factor Authentication > Manage Methods**.
2. Click **Add Another Method** and repeat the setup steps above.
3. Having at least two MFA methods is strongly recommended to avoid lockouts when traveling or replacing devices.

**Lost or replaced your MFA device:**

1. Use a saved **backup code** to log in at `myaccount.siliconvalleytech.co`.
2. Go to **Security > Multi-Factor Authentication**, remove the old device, and add your new one following the setup steps above.
3. If you have no backup codes and no access to your old device, submit a ticket labeled "MFA Reset – Lost Device." Identity verification is required before MFA can be reset on your account.

---

## 4. Persistent MFA Authentication Failures

If MFA codes are consistently rejected as invalid:

1. Confirm the date and time on your phone/authenticator device are set to **automatic/network time** — MFA codes are time-based and will fail if the device clock has drifted.
2. If using SMS, confirm you have signal and haven't recently changed phone numbers without updating your account.
3. If using an authenticator app, remove the account entry in the app and re-add it by scanning a freshly generated QR code from **Security > Multi-Factor Authentication > Manage Methods**.
4. If failures continue across multiple platforms (VPN, email, internal apps) simultaneously, this may indicate a credential sync issue. Submit a ticket labeled "MFA Sync Issue" and list every platform affected.

---

## 5. Requesting Access to a Shared Drive or Folder

Use this process for shared drives, DB storage folders, department folders, or cloud storage (Box, Google Drive, SharePoint).

1. Go to the IT Service Portal and select **New Request > Data/Folder Access**.
2. Enter the exact folder path or drive name. If unsure, ask a current member of that team for the path, or include the folder owner's name.
3. Select the access level: **Read Only**, **Read/Write**, or **Full Control**.
4. Enter the **folder owner or department manager's email** for approval.
5. Submit and note your ticket number.

**Typical turnaround:** 1–2 business days after approval.

**If you're getting permission errors on a drive you previously had access to:**

1. Confirm you're logged in with your correct company account (not a personal or cached account).
2. Try accessing the drive from a different device or browser session to rule out a local caching issue.
3. If the error persists, submit a ticket labeled "Access Issue – Previously Working" and include a screenshot of the exact error message. Do not attempt manual permission changes yourself — folder permissions are managed centrally and require an audit trail for compliance.

---

## 6. Requesting Access to a Cloud Platform or Business Tool

For platforms such as Salesforce (SFDC), Box, or other business-critical systems:

1. Submit a request via the IT Service Portal under **New Request > Software Access** (see the Software Access & Troubleshooting Guide for full steps).
2. Include the specific module or record type you need access to (e.g., "Salesforce – Sales Pipeline Dashboard, Read Only").
3. Manager approval is required for all cloud platform access requests.

---

## 7. Requesting Account Access for a New or Transferring Employee

Use this process when a teammate is joining your team or needs access for a new project.

1. Go to the IT Service Portal and select **New Request > Account Access on Behalf of Another User**.
2. Enter the employee's full name and company email address.
3. List each specific tool/system needed (e.g., JIRA – Product Development Board).
4. Enter the requesting manager's email for approval — this can be you if you are their manager, or their manager if you are requesting on their behalf.
5. If the requester is not the employee's direct manager, add the manager's email in the "CC for approval" field to confirm authorization.
6. Submit. Access will be provisioned within 1–2 business days of approval.

---

## 8. Reviewing or Removing Your Own Account Access

1. Log into `myaccount.siliconvalleytech.co` and go to **My Access**.
2. Review the list of tools and folders you currently have access to.
3. If you no longer need access to something (e.g., after a project ends), click **Request Removal** next to that item so licenses and permissions can be reallocated.

---

## 9. When to Escalate Directly to IT (Skip Self-Service Steps)

Submit a ticket immediately, without attempting the self-service steps above, if:

- You notice **account activity you don't recognize** (logins, password changes, or emails you didn't send).
- You are permanently locked out with **no working verification method** and no backup codes.
- An access request involves **sensitive or regulated data** (finance, legal, HR, customer records).
- You suspect a **phishing attempt** related to a password reset or MFA prompt — do not click any links; report it instead (see the Security & MFA Handbook for reporting steps).

---

## 10. How to Submit a Ticket

1. Go to `itsupport.siliconvalleytech.co` and select **New Request > Report an Issue**.
2. Choose **Account** as the category.
3. Include:
   - A clear, specific subject line
   - Steps you've already tried (reference the section number from this guide)
   - Screenshots or error messages, if available
   - Your device name/asset tag
4. Set the priority honestly:
   - **Low** – Minor inconvenience, no work impact
   - **Medium** – Inconvenient but workable
   - **High** – Blocking your work
   - **Urgent** – Suspected security incident, or blocking multiple people/critical business processes
5. Submit and note your ticket number for follow-up.

---

*For questions about this guide, contact IT Support at itsupport@siliconvalleytech.co.*
