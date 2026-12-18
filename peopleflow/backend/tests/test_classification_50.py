"""50+ synthetic employee request classification accuracy tests."""

from app.ai.classifier import classify_employee_request

# 52 diverse realistic employee request examples: (message, expected_department, expected_requires_approval)
SYNTHETIC_REQUEST_DATASET = [
    # IT Hardware (requires approval)
    ("I need a laptop for my new project.", "IT", True),
    ("My MacBook is 4 years old and I need a replacement laptop.", "IT", True),
    ("Please provide an external 27-inch monitor for my desk.", "IT", True),
    ("I need a wireless keyboard and mouse for remote work.", "IT", True),
    ("Can I get a USB-C docking station and charger?", "IT", True),
    ("Requesting a noise-cancelling headset for client calls.", "IT", True),
    ("Need a new webcam for daily standup meetings.", "IT", True),
    ("Requesting hardware upgrade for my workstation desktop.", "IT", True),
    # IT Software Access (requires approval)
    ("I need access to Figma for the product redesign.", "IT", True),
    ("Please grant me a Jira and GitHub repository license.", "IT", True),
    ("Need AWS console access for the staging environment.", "IT", True),
    ("Can I get a Notion workspace license?", "IT", True),
    ("I need VPN access configured for my account.", "IT", True),
    ("Requesting Adobe Creative Cloud software license.", "IT", True),
    ("Please provision Postman enterprise access for API testing.", "IT", True),
    ("Need a Slack channel admin software permission.", "IT", True),
    # IT Access & Account Issues (no approval required)
    ("I cannot access my company email since this morning.", "IT", False),
    ("My SSO password is locked out and I cannot log in.", "IT", False),
    ("Outlook keeps crashing whenever I open attachments.", "IT", False),
    ("Office wifi network disconnects every 10 minutes.", "IT", False),
    ("My MFA 2FA authenticator token is not working.", "IT", False),
    ("The printer on the 3rd floor is showing a paper jam error.", "IT", False),
    ("Laptop screen flickers and has a broken screen hinge.", "IT", False),
    ("I cannot access Gmail from my work browser.", "IT", False),
    # Payroll & Salary Support
    ("I need my payslip for November 2026.", "Payroll", False),
    ("Why was there an extra tax deduction in my salary this month?", "Payroll", False),
    ("I want to update my bank account details for salary credit.", "Payroll", False),
    ("Where can I download my Form 16 tax statement?", "Payroll", False),
    ("When is the salary credit date for December payroll?", "Payroll", False),
    ("My provident fund PF contribution looks incorrect on my pay slip.", "Payroll", False),
    ("Need clarification on TDS deduction and bonus payout.", "Payroll", False),
    # Finance Reimbursements (requires approval)
    ("I want to submit a travel reimbursement for my client visit.", "Finance", True),
    ("Please reimburse my hotel bill and flight invoice from Mumbai.", "Finance", True),
    ("Submitting monthly home internet bill expense claim.", "Finance", True),
    ("Need reimbursement for the client dinner receipt.", "Finance", True),
    ("How do I claim my conference hotel expense reimbursement?", "Finance", True),
    # HR Leave & WFH & Documents & DSAR
    ("I want to apply for annual leave next week.", "HR", True),
    ("Taking 2 days of sick day time off due to fever.", "HR", True),
    ("Can I request work from home on Thursday and Friday?", "HR", True),
    ("I need an experience letter for my visa application.", "HR", True),
    ("Requesting an official employment verification letter.", "HR", True),
    ("I need a relieving letter from HR.", "HR", True),
    ("I want to submit a DSAR request to export all my personal data.", "HR", True),
    ("Please share my onboarding schedule and joining date details.", "HR", False),
    ("What is the probation review policy in the employee handbook?", "HR", False),
    # Admin / Facilities
    ("I want to report an office maintenance issue in Conference Room B.", "Admin", False),
    ("The air conditioning AC in Bay 4 is not cooling.", "Admin", False),
    ("My ergonomic office chair armrest is broken.", "Admin", False),
    ("I lost my physical ID card badge and need a replacement.", "Admin", False),
    ("Requesting a basement parking slot and locker.", "Admin", False),
    # Learning & Development
    ("I want approval for an AWS certification training course.", "Learning and Development", True),
    ("Requesting Udemy upskilling workshop sponsorship.", "Learning and Development", True),
]


def test_50_plus_synthetic_classification_accuracy():
    """Verify at least 50 synthetic requests classify with >= 90% measured accuracy."""
    assert len(SYNTHETIC_REQUEST_DATASET) >= 50

    correct_dept = 0
    correct_approval = 0
    mismatches = []

    for message, expected_dept, expected_approval in SYNTHETIC_REQUEST_DATASET:
        result = classify_employee_request(message)
        if result.department == expected_dept:
            correct_dept += 1
        else:
            mismatches.append((message, expected_dept, result.department))
        if result.requires_approval == expected_approval:
            correct_approval += 1

    total = len(SYNTHETIC_REQUEST_DATASET)
    dept_accuracy = correct_dept / total
    approval_accuracy = correct_approval / total

    assert dept_accuracy >= 0.92, f"Department accuracy {dept_accuracy:.2%} too low. Mismatches: {mismatches}"
    assert approval_accuracy >= 0.92, f"Approval accuracy {approval_accuracy:.2%} too low."


def test_slash_command_optional_shortcut():
    res_plain = classify_employee_request("I need a laptop for work")
    res_slash = classify_employee_request("/it I need a laptop for work")
    assert res_plain.department == "IT"
    assert res_slash.department == "IT"
