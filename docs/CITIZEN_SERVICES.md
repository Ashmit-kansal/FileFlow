# Citizen services and clerk-assisted registration

FileFlow supports five roles. Citizen self-service and clerk assistance create records in the same departmental workflow; neither path replaces the other.

## Citizen login and profile

Open the application and choose **Citizen portal**. The seeded citizen account is `citizen@fileflow.app` with password `FileFlow@123`. To use a separate account, choose **Create citizen account**, enter a name, email and password of at least eight characters, and optionally a phone number. After successful registration, sign in using that password. Registration cannot create a staff account.

**My profile** allows changes to name, phone and locality. Email is read-only. Profile changes do not rewrite the original details of previous submissions.

## Submit and track online

1. Choose **New submission**.
2. Select **Application** for a service request or **Complaint** to report a problem.
3. Select the responsible department, add a subject and describe the request.
4. Submit. A tracking number is generated and a real file enters that department's staff register at **Submission**.
5. Download or print the receipt if needed. Choose **My submissions** to select the record and see its current stage, progress history and messages.
6. Use the message form to provide clarifications requested by staff. Resolved submissions remain visible but cannot receive citizen replies.

Citizens cannot choose risk, priority, approval status or ownership. Staff decide subsequent progression. All new citizen submissions use Normal impact initially.

## Help for people without digital access

In **Staff workspace**, sign in as `clerk@fileflow.app`, then choose **Citizen assistance**.

The clerk enters the applicant name, optional phone number, submission type, subject and details. No email address, password or online account is required. The department is restricted to the clerk's assigned department. For a different department, the applicant should visit the corresponding service desk; an administrator can create a clerk account for that department.

After registration, give the applicant the tracking number and private access code using **Download receipt** or **Print receipt**. The code is displayed only at creation. Keep it private: anyone holding the receipt can view published tracking updates or claim the submission into a citizen account. The application stores only a hash of the code.

The applicant may return to the service desk with the tracking number. The clerk can search the department's file register and explain the current status in person. The **Register / import** screen remains available for staff workflow snapshots and JSON imports.

## Receipt tracking and later account access

On the login page, choose **Track a receipt**. Enter both tracking number and private access code. No login is necessary, but a file ID alone cannot reveal the status. The response includes the subject, type, department, current stage, movement dates and published messages. Applicant name, contact phone, submitted description and internal staff data are excluded from this receipt view.

If the applicant later creates an account, they can choose **Link a receipt**, enter the same two values and attach the unowned submission to that account. Linking invalidates the receipt code; future tracking is through the signed-in account. Only one account can claim a receipt.

Online citizen submissions are already linked to their creator and do not receive a claim code.

## Staff follow-up

Applications and complaints appear in the normal staff queue, labelled with submission type and intake channel. Open a file to see its **Citizen submission** section, original applicant details and public conversation.

The clerk or officer can write an **Update visible to the citizen** and select **Publish citizen update**. This is a separate action from adding an internal remark. Use it for progress explanations, requests for missing information and resolution explanations. Do not put sensitive details into public updates, since valid receipt holders can read them.

Stage movements automatically appear in citizen tracking. Internal movement notes, officer decisions, internal remarks, AI scores and delay diagnoses stay private. Citizen replies are displayed in the staff conversation; they do not replace the latest internal remark used for NLP analysis. The officer's existing approval controls and audit trail remain in place.

## Data and storage

Citizen tables are `citizen_profiles`, `citizen_submissions` and `public_updates`. Existing users, files, movements, analyses and audit history are preserved. Startup creates missing tables and ensures the seeded citizen account exists idempotently.

## Operational notes

- Profiles and submission records persist in SQLite; login sessions remain in memory and require sign-in after server restart.
- Receipt codes cannot be recovered from the database.
- Updates are visible inside the application and refresh over the existing WebSocket mechanism.
