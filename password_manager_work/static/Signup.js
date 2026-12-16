// ========================================
// GLOBAL VARIABLES
// ========================================

let countdown = null;
let timeLeft = 300;
let otpExpired = true;
let otpVerified = false;

const form = document.querySelector(".B_signinForm form");

const sendButton = document.getElementById("B_but1");
const verifyButton = document.getElementById("B_but2");
const registerButton = document.getElementById("B_but3");

const nameInput = document.getElementById("B_Name");
const ageInput = document.getElementById("B_age1");
const emailInput = document.getElementById("B_email");

const phoneInput = form.querySelector('input[type="tel"]');

const passwordInputs = form.querySelectorAll(
    'input[type="password"]'
);

const password1 = passwordInputs[0];
const password2 = passwordInputs[1];

const otpInputs = document.querySelectorAll(".otp-input");

// Prevent HTML's existing password pattern from blocking special characters.
// We'll validate passwords ourselves.
form.noValidate = true;

// Verify button must not submit the registration form.
verifyButton.type = "button";
document.getElementById("A_LoginBut")?.addEventListener("click", () => {
    window.location.href = "/Login";
});


// ========================================
// TIMER
// ========================================

function startTimer() {

    clearInterval(countdown);

    timeLeft = 300;

    otpExpired = false;
    otpVerified = false;

    verifyButton.disabled = false;

    let timer = document.getElementById("otpTimer");

    if (!timer) {

        timer = document.createElement("h4");
        timer.id = "otpTimer";

        sendButton.after(timer);
    }

    function updateTimer() {

        let minutes = Math.floor(timeLeft / 60);
        let seconds = timeLeft % 60;

        timer.textContent =
            String(minutes).padStart(2, "0") + ":" +
            String(seconds).padStart(2, "0");

        if (timeLeft <= 0) {

            clearInterval(countdown);

            otpExpired = true;

            timer.textContent = "OTP Expired!";

            verifyButton.disabled = true;

            sendButton.disabled = false;

            return;
        }

        timeLeft--;
    }

    updateTimer();

    countdown = setInterval(updateTimer, 1000);
}


// ========================================
// SEND OTP
// ========================================

async function sendOTP() {

    const name = nameInput.value.trim();
    const age = ageInput.value;
    const email = emailInput.value.trim();

    const gender = document.querySelector(
        'input[name="Gender"]:checked'
    );

    if (!name || !age || !email || !gender) {

        alert("Please enter all required details.");

        return;
    }

    if (Number(age) < 18 || Number(age) > 150) {

        alert("Age must be between 18 and 150.");

        return;
    }

    try {

        sendButton.disabled = true;

        const response = await fetch("/send-OTP", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                name: name,
                age: age,
                gender: gender.value,
                email: email

            })

        });

        const data = await response.json();

        if (!response.ok) {

            alert(data.message);

            sendButton.disabled = false;

            return;
        }

        alert(data.message);

        // Clear old OTP inputs.
        otpInputs.forEach(input => {
            input.value = "";
            input.disabled = false;
        });

        startTimer();

        sendButton.disabled = false;

    }

    catch (error) {

        console.error(error);

        alert("Unable to send OTP.");

        sendButton.disabled = false;
    }
}


// ========================================
// VERIFY OTP
// ========================================

async function verifyOTP() {

    if (otpExpired) {

        alert("OTP expired. Please request a new OTP.");

        return;
    }

    const otp = Array.from(otpInputs)
        .map(input => input.value.trim())
        .join("");

    if (!/^\d{4}$/.test(otp)) {

        alert("Please enter all 4 OTP digits.");

        return;
    }

    try {

        verifyButton.disabled = true;

        const response = await fetch("/verify-OTP", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                email: emailInput.value.trim(),
                otp: otp

            })

        });

        const data = await response.json();

        if (!response.ok) {

            alert(data.message);

            verifyButton.disabled = false;

            return;
        }

        // OTP verified successfully.

        clearInterval(countdown);

        otpVerified = true;
        otpExpired = false;

        alert("Email verified successfully!");

        lockPersonalDetails();

        // Disable OTP inputs and buttons.
        otpInputs.forEach(input => {
            input.disabled = true;
        });

        verifyButton.disabled = true;
        sendButton.disabled = true;

        const timer = document.getElementById("otpTimer");

        if (timer) {
            timer.remove();
        }

    }

    catch (error) {

        console.error(error);

        alert("OTP verification failed.");

        verifyButton.disabled = false;
    }
}


// ========================================
// LOCK PERSONAL DETAILS
// ========================================

function replaceInputWithText(input) {

    const text = document.createElement("span");

    text.textContent = input.value;

    text.className = "B_lockedText";

    input.replaceWith(text);
}


function lockPersonalDetails() {

    // Name
    replaceInputWithText(nameInput);

    // Age
    replaceInputWithText(ageInput);

    // Email
    replaceInputWithText(emailInput);

    // Gender
    const gender = document.querySelector(
        'input[name="Gender"]:checked'
    );

    const genderContainer = document.getElementById("B_Gender");

    const genderText = document.createElement("span");

    genderText.textContent = gender ? gender.value : "";

    genderText.className = "B_lockedText";

    // Preserve the Gender heading.
    genderContainer.querySelectorAll("div").forEach(div => {
        div.remove();
    });

    genderContainer.appendChild(genderText);
}


// ========================================
// PASSWORD VALIDATION
// ========================================

function validatePassword(password) {

    if (password.length < 8) {

        return "Password must contain at least 8 characters.";
    }

    if (!/[A-Z]/.test(password)) {

        return "Password must contain at least one capital letter.";
    }

    if (!/[!@#$%^&*(),.?":{}|<>_\-+=\[\]\\\/;'`~]/.test(password)) {

        return "Password must contain at least one special character.";
    }

    if (!/[a-zA-Z]/.test(password)) {

        return "Password must contain at least one letter.";
    }

    // Reject adjacent consecutive digits:
    // 12, 23, 34, 21, 98, etc.

    for (let i = 0; i < password.length - 1; i++) {

        const first = Number(password[i]);
        const second = Number(password[i + 1]);

        if (
            Number.isInteger(first) &&
            Number.isInteger(second) &&
            Math.abs(first - second) === 1
        ) {

            return "Password must not contain consecutive numbers.";
        }
    }

    return null;
}


// ========================================
// REGISTER
// ========================================

async function registerUser() {

    if (!otpVerified) {

        alert("Please verify your email first.");

        return;
    }

    const phone = phoneInput.value.trim();

    const password = password1.value;
    const confirmPassword = password2.value;

    if (!/^\d{10}$/.test(phone)) {

        alert("Enter a valid 10-digit phone number.");

        return;
    }

    const passwordError = validatePassword(password);

    if (passwordError) {

        alert(passwordError);

        return;
    }

    if (password !== confirmPassword) {

        alert("Passwords do not match.");

        return;
    }

    const gender = document.querySelector(
        'input[name="Gender"]:checked'
    );

    // These fields have already been replaced with text.
    const name = document.querySelector("#B_name .B_lockedText").textContent;
    const age = document.querySelector("#B_age .B_lockedText").textContent;
    const email = document.querySelector("#B_enterEmail .B_lockedText").textContent;

    try {

        registerButton.disabled = true;

        const response = await fetch("/register", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                name: name,
                age: age,
                gender: gender ? gender.value : getLockedGender(),
                email: email,
                phone: phone,
                password: password

            })

        });

        const data = await response.json();

        if (!response.ok) {

            alert(data.message);

            registerButton.disabled = false;

            return;
        }

        alert(data.message);

        form.reset();

        window.location.href = "/Login"

    }

    catch (error) {

        console.error(error);

        alert("Registration failed.");

        registerButton.disabled = false;
    }
}


// Get gender after the radio buttons have been replaced.
function getLockedGender() {

    return document.querySelector("#B_Gender .B_lockedText")?.textContent || "";
}


// ========================================
// EVENT LISTENERS
// ========================================

sendButton.addEventListener("click", sendOTP);

verifyButton.addEventListener("click", verifyOTP);

form.addEventListener("submit", function(event) {

    event.preventDefault();

    registerUser();

});


// ========================================
// PREVIOUS BUTTON
// ========================================

const previous = document.getElementById("B_but0");

previous.onclick = function() {

    if (window.history.length > 1) {

        window.history.back();

    } else {

        window.location.href = "/";
    }
};