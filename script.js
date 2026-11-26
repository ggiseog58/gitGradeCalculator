let allGradesData = [];
let filteredGrades = [];
let currentFilter = 'all';
let sessionTimerInterval = null;
let sessionTimeLeft = 180;

function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function isMajorType(typeText) {
    const text = String(typeText || '');
    return text.includes('전공') || text.includes('전필') || text.includes('전선');
}

function isFailGrade(grade) {
    return grade === 'F' || grade === 'NP' || grade === 'U' || grade === 'Fail';
}

function isPassOnlyGrade(grade) {
    return grade === 'P' || grade === 'S' || grade === 'Pass';
}

function startSessionTimer() {
    clearInterval(sessionTimerInterval);
    sessionTimeLeft = 180;
    updateTimerDisplay();

    sessionTimerInterval = setInterval(() => {
        sessionTimeLeft--;
        updateTimerDisplay();

        if (sessionTimeLeft <= 0) {
            clearInterval(sessionTimerInterval);
            alert('보안을 위해 세션이 만료되었습니다. 다시 로그인해주세요.');
            logout();
        }
    }, 1000);
}

function updateTimerDisplay() {
    const min = String(Math.floor(sessionTimeLeft / 60)).padStart(2, '0');
    const sec = String(sessionTimeLeft % 60).padStart(2, '0');
    const timerSpan = document.getElementById('timerCountdown');
    if (timerSpan) timerSpan.innerText = `${min}:${sec}`;
}

document.addEventListener('DOMContentLoaded', async () => {
    try {
        const res = await fetch('/api/stats');
        if (res.ok) {
            const data = await res.json();
            if (typeof data.count === 'number') {
                document.getElementById('userCountDisplay').innerText = data.count;
            }
        }
    } catch (err) {
        console.error('Failed to load stats:', err);
    }
});

document.getElementById('loginForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const userId = document.getElementById('userId').value.trim();
    const userPw = document.getElementById('userPw').value;

    if (!userId || !userPw) return;

    document.getElementById('loginView').classList.remove('active');
    document.getElementById('loadingOverlay').classList.add('active');

    try {
        const response = await fetch('/api/scrape', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ user_id: userId, user_pw: userPw })
        });

        const result = await response.json();

        if (result.success) {
            allGradesData = result.data.map((g, idx) => ({ ...g, _id: idx, selected: true }));
            currentFilter = 'all';
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelector('.tab[data-filter="all"]').classList.add('active');
            filteredGrades = [...allGradesData];

            document.getElementById('loadingOverlay').classList.remove('active');
            document.getElementById('dashboardView').classList.add('active');

            renderTable();
            calculateGrades();
            startSessionTimer();
        } else {
            alert(result.error || '성적 조회 중 오류가 발생했습니다.');
            document.getElementById('loadingOverlay').classList.remove('active');
            document.getElementById('loginView').classList.add('active');
        }
    } catch (err) {
        alert('서버 연결에 실패했습니다.');
        document.getElementById('loadingOverlay').classList.remove('active');
        document.getElementById('loginView').classList.add('active');
    }
});

function getGradeColorClass(grade) {
    const g = String(grade || '');
    if (g.includes('A')) return 'grade-A';
    if (g.includes('B')) return 'grade-B';
    if (g.includes('C')) return 'grade-C';
    if (g.includes('D')) return 'grade-D';
    if (g.includes('F')) return 'grade-F';
    if (isPassOnlyGrade(g)) return 'grade-P';
    return '';
}

function renderTable() {
    const tbody = document.getElementById('gradesBody');
    tbody.innerHTML = '';

    filteredGrades.forEach((item) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${escapeHtml(item.year)}</td>
            <td>${escapeHtml(item.semester)}</td>
            <td>${escapeHtml(item.type)}</td>
            <td>${escapeHtml(item.name)}</td>
            <td>${escapeHtml(item.credits)}</td>
            <td><span class="grade-badge ${getGradeColorClass(item.grade)}">${escapeHtml(item.grade)}</span></td>
            <td>${escapeHtml(item.score)}</td>
            <td><input type="checkbox" class="row-checkbox" ${item.selected ? 'checked' : ''} onchange="toggleSelect(${item._id})"></td>
        `;
        tbody.appendChild(tr);
    });
}

function toggleSelect(itemId) {
    const target = allGradesData.find(g => g._id === itemId);
    if (!target) return;
    target.selected = !target.selected;
    calculateGrades();
}

function filterGrades(type) {
    currentFilter = type;
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    const activeTab = document.querySelector(`.tab[data-filter="${type}"]`);
    if (activeTab) activeTab.classList.add('active');

    if (type === 'all') {
        filteredGrades = [...allGradesData];
    } else if (type === 'major') {
        filteredGrades = allGradesData.filter(g => isMajorType(g.type));
    } else if (type === 'ge') {
        filteredGrades = allGradesData.filter(g => !isMajorType(g.type));
    }
    renderTable();
}

document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', (e) => {
        filterGrades(e.currentTarget.dataset.filter);
    });
});

function calculateGrades() {
    let totalCredits = 0;
    let majorCredits = 0;
    let geCredits = 0;
    let totalScoreSum = 0;
    let totalScoreCredits = 0;
    let majorScoreSum = 0;
    let majorScoreCredits = 0;

    allGradesData.forEach(item => {
        if (!item.selected) return;
        if (isFailGrade(item.grade)) return;

        const cred = parseFloat(item.credits) || 0;
        const score = parseFloat(item.score) || 0;

        totalCredits += cred;

        if (!isPassOnlyGrade(item.grade)) {
            totalScoreSum += cred * score;
            totalScoreCredits += cred;
        }

        if (isMajorType(item.type)) {
            majorCredits += cred;
            if (!isPassOnlyGrade(item.grade)) {
                majorScoreSum += cred * score;
                majorScoreCredits += cred;
            }
        } else {
            geCredits += cred;
        }
    });

    const overallGPA = totalScoreCredits > 0 ? (totalScoreSum / totalScoreCredits).toFixed(2) : '0.00';
    const majorGPA = majorScoreCredits > 0 ? (majorScoreSum / majorScoreCredits).toFixed(2) : '0.00';

    document.getElementById('sumTotalCredits').innerHTML = `${totalCredits} <span class="unit">학점</span>`;
    document.getElementById('sumMajorCredits').innerHTML = `${majorCredits} <span class="unit">학점</span>`;
    document.getElementById('sumGECredits').innerHTML = `${geCredits} <span class="unit">학점</span>`;

    document.getElementById('sumGPA').innerText = overallGPA;
    document.getElementById('sumMajorGPA').innerText = majorGPA;

    const reqM = Math.max(1, parseFloat(document.getElementById('reqMajor').value) || 1);
    const reqGE = Math.max(1, parseFloat(document.getElementById('reqGE').value) || 1);
    const reqTot = Math.max(1, parseFloat(document.getElementById('reqTotal').value) || 1);

    document.getElementById('progTotal').style.width = Math.min(100, (totalCredits / reqTot) * 100) + '%';
    document.getElementById('progMajor').style.width = Math.min(100, (majorCredits / reqM) * 100) + '%';
    document.getElementById('progGE').style.width = Math.min(100, (geCredits / reqGE) * 100) + '%';

    document.getElementById('remMajor').innerText = Math.max(0, reqM - majorCredits);
    document.getElementById('remGE').innerText = Math.max(0, reqGE - geCredits);
    document.getElementById('remTotal').innerText = Math.max(0, reqTot - totalCredits);
}

function logout() {
    clearInterval(sessionTimerInterval);
    allGradesData = [];
    filteredGrades = [];
    document.getElementById('gradesBody').innerHTML = '';
    document.getElementById('dashboardView').classList.remove('active');
    document.getElementById('loginView').classList.add('active');
    document.getElementById('loginForm').reset();
}
