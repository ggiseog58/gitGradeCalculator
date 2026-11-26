import os
import shutil
import tempfile
import time
import uuid

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

LOGIN_URL = "https://info.seowon.ac.kr/com/SsoCtr/ssoLogin.do"
GRADE_URL = (
    "https://info.seowon.ac.kr/por/ct?info="
    "eyJtZW51SWQiOiJNMTAyOTQ3IiwicGdtSWQiOiJQMDAxNzIyIiwidnVlTWVudUlkIjoiTTEwNjAyMSIs"
    "Im1lbnVObSI6IjdLQ0U3TEswN1pXWjZyaXc3SVN4N0tDQjdLR3c3WnFNS2c9PSIs"
    "Im1lbnVFbmdObSI6IlQzWmxjbUZzYkNCSFVFRT0ifQ=="
)
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def _build_chrome_options(user_data_dir):
    options = Options()
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-software-rasterizer")
    options.add_argument("--disable-crash-reporter")
    options.add_argument("--disable-logging")
    options.add_argument("--remote-debugging-port=0")
    options.add_argument("--blink-settings=imagesEnabled=false")
    options.add_argument("--lang=ko-KR")
    options.add_argument(f"user-agent={USER_AGENT}")
    options.add_argument("--accept-lang=ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7")
    return options


def _create_driver(chrome_options):
    chrome_driver_path = shutil.which("chromedriver")
    if chrome_driver_path:
        service = Service(chrome_driver_path)
    else:
        service = Service(ChromeDriverManager().install())

    last_error = None
    for attempt in range(3):
        try:
            driver = webdriver.Chrome(service=service, options=chrome_options)
            driver.set_page_load_timeout(120)
            driver.set_script_timeout(120)
            return driver
        except Exception as err:
            last_error = err
            if attempt < 2:
                time.sleep(1.5)

    raise RuntimeError(f"브라우저 실행에 실패했습니다: {last_error}")


def _find_semester_select(driver):
    for select_elem in driver.find_elements(By.TAG_NAME, "select"):
        options = select_elem.find_elements(By.TAG_NAME, "option")
        if any("학기" in opt.text for opt in options):
            return select_elem
    return None


def _parse_grade_table(page_source, year_val, sem_val):
    soup = BeautifulSoup(page_source, "html.parser")
    target_table = None

    for table in soup.find_all("table"):
        headers = [th.text.strip().replace(" ", "") for th in table.find_all("th")]
        joined = "".join(headers)
        if "교과목명" in joined or "성적" in joined:
            target_table = table
            break

    if target_table is None:
        return []

    tbody = target_table.find("tbody") or target_table
    parsed = []
    for row in tbody.find_all("tr"):
        cols = row.find_all("td")
        if len(cols) < 5:
            continue

        try:
            credits_num = float(cols[2].text.strip())
        except ValueError:
            credits_num = 0.0

        parsed.append(
            {
                "year": year_val,
                "semester": sem_val,
                "type": cols[0].text.strip(),
                "name": cols[1].text.strip(),
                "credits": credits_num,
                "grade": cols[3].text.strip(),
                "score": cols[4].text.strip(),
            }
        )
    return parsed


def get_grades(user_id, user_pw):
    driver = None
    user_data_dir = os.path.join(tempfile.gettempdir(), f"chrome_{uuid.uuid4().hex}")
    all_grades = []

    try:
        chrome_options = _build_chrome_options(user_data_dir)
        driver = _create_driver(chrome_options)

        # 포털 로그인
        driver.get(LOGIN_URL)
        try:
            WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "loginId")))
            driver.find_element(By.ID, "loginId").send_keys(user_id)
            driver.find_element(By.ID, "pswd").send_keys(user_pw)
            driver.find_element(By.CSS_SELECTOR, "button.p-login").click()
        except Exception:
            return {"success": False, "error": "로그인 화면을 찾을 수 없거나 아이디/비밀번호가 올바르지 않습니다."}

        time.sleep(6)

        # 전체 학기 성적 조회 화면 이동
        driver.get(GRADE_URL)
        time.sleep(10)

        try:
            driver.execute_script(
                """
                var els = document.querySelectorAll('*');
                for (var i = 0; i < els.length; i++) {
                    if (els[i].textContent.includes('전체학기성적조회') && els[i].children.length === 0) {
                        try { els[i].click(); break; } catch (e) {}
                    }
                }
                """
            )
            time.sleep(5)
        except Exception:
            pass

        # 성적 테이블이 렌더링된 iframe 탐색
        target_frame = None
        for iframe in driver.find_elements(By.TAG_NAME, "iframe"):
            try:
                driver.switch_to.frame(iframe)
                try:
                    WebDriverWait(driver, 10).until(
                        lambda d: "평점평균" in d.find_element(By.TAG_NAME, "body").text
                    )
                    target_frame = iframe
                    break
                except Exception:
                    driver.switch_to.default_content()
            except Exception:
                driver.switch_to.default_content()

        if target_frame is None and _find_semester_select(driver) is None:
            return {
                "success": False,
                "error": "성적 조회 화면을 불러오지 못했습니다. 아이디·비밀번호 또는 포털 상태를 확인해주세요.",
            }

        target_select = _find_semester_select(driver)
        if target_select is None:
            return {"success": False, "error": "학기 선택 메뉴를 찾을 수 없습니다."}

        num_options = len(Select(target_select).options)

        for idx in range(num_options):
            try:
                select_elem = _find_semester_select(driver)
                if select_elem is None:
                    continue

                current_sel = Select(select_elem)
                opt_text = current_sel.options[idx].text.strip()
                if "전체" in opt_text:
                    continue

                parts = opt_text.split("-")
                year_val = parts[0] if len(parts) >= 2 else opt_text
                sem_val = parts[1] if len(parts) >= 2 else ""

                current_sel.select_by_index(idx)
                time.sleep(2)

                all_grades.extend(_parse_grade_table(driver.page_source, year_val, sem_val))
            except Exception:
                continue

        unique_grades = []
        seen = set()
        for item in all_grades:
            key = f"{item['year']}-{item['semester']}-{item['name']}"
            if key not in seen:
                seen.add(key)
                unique_grades.append(item)

        if not unique_grades:
            return {
                "success": False,
                "error": "조회된 성적 데이터가 없습니다. 로그인 정보나 등록된 성적 내역을 확인해주세요.",
            }

        return {"success": True, "data": unique_grades}

    except Exception as err:
        return {"success": False, "error": f"성적 조회 중 오류가 발생했습니다: {err}"}
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
        if os.path.exists(user_data_dir):
            shutil.rmtree(user_data_dir, ignore_errors=True)
