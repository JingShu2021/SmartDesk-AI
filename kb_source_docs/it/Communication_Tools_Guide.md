# Communication Tools Guide

**Department:** IT Support
**Audience:** All Employees
**Last Updated:** July 2026

---

## 1. Purpose

This guide covers setup and access requests for the company's core communication tools: Slack, Zoom, company email on mobile devices, and the intranet. For general software access requests not covered here, see the Software Access & Troubleshooting Guide.

---

## 2. Slack Workspace Access

### 2.1 Joining the Company Slack Workspace

1. New employees receive a Slack invitation email automatically on their first day. Check your company email inbox and spam folder for an email from Slack with the subject "You've been invited to join SiliconValleyTech."
2. Click **Join Now** in the invitation email and sign in using your company SSO credentials.
3. Complete your profile: set your display name (First Last), upload a profile photo, and set your job title under **Profile > Edit Profile**.

**If you don't receive an invitation within your first day:**

Submit a ticket labeled "Slack Workspace Access Request" including your start date and manager's name.

### 2.2 Requesting Access to Specific Channels

1. Public channels can be joined directly: click the **+** next to "Channels" in the Slack sidebar, select **Browse channels**, and click **Join** on any public channel.
2. For **private channels**, request access from the channel owner or your manager directly within Slack, since private channel membership requires an existing member to add you.
3. If you need access to a restricted or department-specific private channel and don't know who manages it, submit a ticket labeled "Slack Channel Access Request" including the channel name and your business justification.

### 2.3 Common Slack Issues

1. **Messages not syncing across devices:** Sign out of Slack completely on all devices (Profile icon > Sign out) and sign back in.
2. **Notifications not working:** Check Slack notification preferences under **Preferences > Notifications**, and separately confirm notification permissions are enabled for Slack in your device's system settings.
3. **Can't find a channel that should exist:** Confirm the channel hasn't been archived (use the search bar and filter by "Archived channels") before assuming it doesn't exist.

---

## 3. Zoom Setup and Meeting Host Access

### 3.1 Installing Zoom

1. Go to `zoom.siliconvalleytech.co` and log in with your company SSO credentials.
2. Download the Zoom client for your operating system from the portal's download page.
3. Run the installer and, when prompted to sign in, select **Sign in with SSO**, then enter your company domain (`siliconvalleytech`) when asked for a company domain/URL.
4. Complete the MFA prompt to finish sign-in.

### 3.2 Requesting Host Access / License Upgrade

Standard accounts include basic meeting capabilities. Host access with extended features (webinars, meetings over 40 minutes with more than 2 participants, cloud recording) requires a licensed account.

1. Submit a ticket labeled "Zoom Host Access Request" via the IT Service Portal under **New Request > Software Access**.
2. Include your business justification (e.g., "Hosting weekly team standups with 8 participants").
3. Enter your manager's email for approval.
4. License upgrades are typically applied within 1–2 business days of approval.

### 3.3 Common Zoom Issues

1. **Meeting cuts off at 40 minutes:** This indicates your account does not have host license access — see Section 3.2 to request an upgrade.
2. **Can't join a meeting / stuck on "Connecting":** Confirm you're connected to a stable network, restart the Zoom client, and confirm you're using the latest version (Zoom app > Check for Updates).
3. **Audio/video not working in a meeting:** Check that Zoom has camera/microphone permissions enabled in your device's system privacy settings, and confirm the correct device is selected under Zoom's audio/video settings (gear icon > Audio/Video).

---

## 4. Company Email on Mobile Devices

### 4.1 Configuring Email on iOS

1. Go to **Settings > Mail > Accounts > Add Account**.
2. Select **Microsoft Exchange** (or **Google Workspace**, depending on your assigned email platform — check with IT if unsure).
3. Enter your company email address and tap **Next**.
4. Sign in with your company SSO credentials and complete the MFA prompt.
5. Choose which data to sync (Mail, Contacts, Calendar) and tap **Save**.
6. If prompted to install a **Mobile Device Management (MDM) profile**, you must accept this — company email cannot be configured on mobile without MDM enrollment, which enables remote wipe capability in case the device is lost or stolen.

### 4.2 Configuring Email on Android

1. Go to **Settings > Accounts > Add Account**.
2. Select **Microsoft Exchange** or **Google Workspace** as appropriate.
3. Enter your company email address and password, then complete SSO sign-in and MFA.
4. Accept the MDM enrollment prompt when it appears — this is required for company email access on Android.
5. Choose your sync preferences (Mail, Contacts, Calendar) and complete setup.

### 4.3 Troubleshooting Mobile Email Configuration

1. **Setup fails or times out:** Confirm you have a stable Wi-Fi or cellular connection and retry.
2. **MDM enrollment prompt doesn't appear:** Confirm your device meets minimum OS requirements (iOS 16+ or Android 12+); older devices are not supported for company email.
3. **Email configured but not syncing new messages:** Remove the account (Settings > Accounts > select account > Delete Account) and re-add it following the steps above.
4. If issues persist after these steps, submit a ticket labeled "Mobile Email Configuration Issue" including your device model, OS version, and the exact error or symptom.

---

## 5. Team Chat Channels and Collaboration Spaces

1. To request access to a team or project-specific chat channel not covered by Section 2.2, submit a ticket labeled "Team Channel Access Request" including the channel/space name and your manager's approval.
2. For cross-department collaboration spaces, include both your manager's email and the receiving department's point of contact for approval.

---

## 6. Intranet Article Submission

1. Log into the intranet at `intranet.siliconvalleytech.co` using your company SSO credentials.
2. Navigate to **Content > Submit Article** (visible only to users with content contributor permissions).
3. If you don't see the **Submit Article** option, you need contributor access — submit a ticket labeled "Intranet Contributor Access Request" including your department and manager's email for approval.
4. Once you have access, draft your article, add any images or attachments, and click **Submit for Review**. Articles are reviewed by the Communications team before publishing, typically within 2 business days.

---

## 7. Diagnostic Information to Gather Before Contacting IT

- Tool affected (Slack, Zoom, Email, Intranet)
- Device type and OS version (for mobile issues)
- Exact error message or screenshot
- Whether the issue affects one device or multiple

---

## 8. When to Escalate Directly to IT (Skip Self-Service Steps)

Submit a ticket immediately, without attempting the self-service steps above, if:

- You suspect unauthorized access to your Slack, Zoom, or email account.
- A communication tool issue is affecting an entire team's ability to meet or communicate during business-critical hours.
- You lose a mobile device that has company email/MDM enrolled — report this immediately per the Security & MFA Handbook, Section 8, so the device can be remotely wiped.

---

## 9. How to Submit a Ticket

1. Go to `itsupport.siliconvalleytech.co` and select **New Request > Report an Issue**.
2. Choose **Communication** as the category.
3. Include the diagnostic information listed in Section 7.
4. Set the priority honestly:
   - **Low** – Minor inconvenience, no work impact
   - **Medium** – Inconvenient but workable
   - **High** – Blocking your work
   - **Urgent** – Security concern, or blocking multiple people/critical business processes
5. Submit and note your ticket number for follow-up.

---

*For questions about this guide, contact IT Support at itsupport@siliconvalleytech.co.*
