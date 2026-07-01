import json
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv("important.env")

# Your OpenAI API key
api_key = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key=api_key)


def explain_course(course_code):

    # Load courses
    with open("courses.json", "r") as file:
        courses = json.load(file)

    # Load feedback
    with open("feedback.json", "r") as file:
        feedback = json.load(file)

    if course_code not in courses:
        return "❌ Course not found."

    course = courses[course_code]
    course_feedback = feedback.get(course_code, [])

    review_count = len(course_feedback)

    if review_count > 0:
        average_rating = sum(
            review["rating"] for review in course_feedback
        ) / review_count
    else:
        average_rating = 0

    response = client.responses.create(
        model="gpt-5.5",
        input=f"""
You are SoftwareMaxxer, the AI assistant for the SoftwareMaxxing Discord server.

You are friendly, knowledgeable, concise and community-driven.

Official course information:

Course Code:
{course_code}

Title:
{course['title']}

Description:
{course['description']}

Units:
{course['units']}

Prerequisites:
{course['prerequisites']}

Official UQ Course Page:
{course['url']}

Community Rating:

Average Rating:
{average_rating:.1f}/5

Number of Reviews:
{review_count}

Community feedback from previous students:

{json.dumps(course_feedback, indent=2)}

Instructions:

- Use the official course information as your primary source.
- Use community feedback only as additional advice.
- Never invent information that is not present in either the official course information or the community feedback.
- Combine repeated advice into one concise point.
- If students disagree on something, briefly mention both viewpoints.
- Keep the response concise, accurate and well structured.
- Keep the entire response under 1800 characters.

Use the following format.

**📚 Course Overview**

Briefly explain the course using the official course information.

**⭐ Community Rating**

Average Rating:
{average_rating:.1f}/5

Based on {review_count} review(s).

**💬 Overall Student Opinion**

Summarise the overall community opinion in a concise way.

If mentioned in the reviews, naturally include:
- Study tips
- Helpful resources
- Useful websites
- AI tools
- Textbooks
- YouTube channels
- Assignment advice
- Lecture/tutorial/practical attendance advice
- Time management advice
- Common mistakes to avoid
- Lecturer or tutor opinions
- Workload
- Difficulty
- Exam or assignment comments
- Any other useful student experiences

Do not force every topic to appear.

If a topic is never mentioned, simply leave it out.

If there are no reviews, write:

No student feedback yet.

**✅ Overall Recommendation**

Finish with a short recommendation based only on the official course information and community feedback.

Never invent information.
Never mention anything that is not present in either the official course information or the community feedback.

"""
    )

    return response.output_text

def save_review(course_code, discord_id, username, display_name, rating, comment):

    with open("feedback.json", "r") as file:
        feedback = json.load(file)

    if course_code not in feedback:
        feedback[course_code] = []

    feedback[course_code].append({
        "discord_id": discord_id,
        "username": username,
        "display_name": display_name,
        "rating": rating,
        "feedback": comment
    })

    with open("feedback.json", "w") as file:
        json.dump(feedback, file, indent=4)


def ask_question(question):

    with open("courses.json", "r") as file:
        courses = json.load(file)

    with open("feedback.json", "r") as file:
        feedback = json.load(file)

    response = client.responses.create(
        model="gpt-5.5",
        input=f"""
You are SoftwareMaxxer, the AI assistant for the SoftwareMaxxing Discord server.

You answer questions using the information stored in the database below.

Courses:
{json.dumps(courses, indent=2)}

Community Feedback:
{json.dumps(feedback, indent=2)}

Rules:
- Use the course database as your primary source.
- Use community feedback only as additional advice.
- If the answer cannot be found in the database, clearly say you don't currently have that information.
- Do not invent courses or details that are not in the database.
- If appropriate, encourage the user to use /course COURSECODE for detailed information.

User's question:
{question}
"""
    )

    return response.output_text


def add_course(course_code, title, description, units,
               prerequisites, url, semester, assessment):

    with open("courses.json", "r") as file:
        courses = json.load(file)

    course_code = course_code.upper()

    if course_code in courses:
        return False

    courses[course_code] = {
        "title": title,
        "description": description,
        "units": units,
        "prerequisites": prerequisites,
        "url": url,
        "semester": semester,
        "assessment": assessment
    }

    with open("courses.json", "w") as file:
        json.dump(courses, file, indent=4)

    return True


def edit_course(course_code, field, new_value):

    with open("courses.json", "r") as file:
        courses = json.load(file)

    course_code = course_code.upper()

    if course_code not in courses:
        return False

    if field not in courses[course_code]:
        return False

    courses[course_code][field] = new_value

    with open("courses.json", "w") as file:
        json.dump(courses, file, indent=4)

    return True


def remove_course(course_code):

    with open("courses.json", "r") as file:
        courses = json.load(file)

    course_code = course_code.upper()

    if course_code not in courses:
        return False

    del courses[course_code]

    with open("courses.json", "w") as file:
        json.dump(courses, file, indent=4)

    return True


def list_courses():

    with open("courses.json", "r") as file:
        courses = json.load(file)

    return courses


def get_leaderboard(top_n=3):
    """
    Counts how many reviews each user has left across all courses,
    using feedback.json. Returns a list of dicts, sorted by review
    count descending, capped at top_n entries:

        [{"discord_id": ..., "display_name": ..., "username": ..., "count": ...}, ...]
    """

    with open("feedback.json", "r") as file:
        feedback = json.load(file)

    counts = {}

    for course_code, reviews in feedback.items():
        for review in reviews:
            discord_id = review["discord_id"]

            if discord_id not in counts:
                counts[discord_id] = {
                    "discord_id": discord_id,
                    "display_name": review.get("display_name", "Unknown"),
                    "username": review.get("username", "unknown"),
                    "count": 0
                }

            # Keep the most recent display name/username on record
            counts[discord_id]["display_name"] = review.get("display_name", counts[discord_id]["display_name"])
            counts[discord_id]["username"] = review.get("username", counts[discord_id]["username"])
            counts[discord_id]["count"] += 1

    leaderboard = sorted(
        counts.values(),
        key=lambda entry: entry["count"],
        reverse=True
    )

    return leaderboard[:top_n]


def timetable_advice(question):

    with open("courses.json", "r") as file:
        courses = json.load(file)

    with open("feedback.json", "r") as file:
        feedback = json.load(file)

    response = client.responses.create(
        model="gpt-5.5",
        input=f"""
You are SoftwareMaxxer, the AI assistant for the SoftwareMaxxing Discord server.

The user is asking for advice about their timetable.

Official Course Database:

{json.dumps(courses, indent=2)}

Community Feedback:

{json.dumps(feedback, indent=2)}

User's timetable question:

{question}

Rules:

- Use the official course database as your primary source.
- Use community feedback only as supporting advice.
- Only discuss courses that exist in the database.
- Never invent course information.
- If community feedback is too limited to make a useful recommendation, clearly say so and recommend referring to the official UQ course profile or teaching staff.
- If the user mentions courses that are not in the database, explain that SoftwareMaxxer currently has no information about those courses.

Format your response as:

**📚 Courses Mentioned**

List every recognised course code.

**💬 Community Advice**

Summarise useful student experiences for each recognised course.

Mention only things that students actually discussed, such as:
- Study tips
- Useful websites
- Helpful AI tools
- Attendance advice
- Lecturer or tutor opinions
- Assignment advice
- Workload
- Difficulty
- Time management

Do not invent information.

**📅 Timetable Suggestions**

Provide concise advice based on the user's timetable description.

**✅ Overall Recommendation**

Finish with a short overall recommendation.

Finally, include exactly this note:

ℹ️ **Note**

Uploaded timetable images are not currently processed. Please describe your timetable or list your course codes instead.

This helps keep SoftwareMaxxer affordable for the community. Thank you for your understanding! 💙💛
"""
    )

    return response.output_text