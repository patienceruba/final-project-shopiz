from django.core.mail import EmailMultiAlternatives
from django.shortcuts import render
from django.utils.html import format_html
from store.models import Category
from django.conf import settings

def send_email_manual(request):
    version = settings.PROJECT_VERSION
    categories = Category.objects.all()
    message_sent = False
    error_message = ""

    if request.method == "POST":
        name = request.POST.get("name")
        email = request.POST.get("email")
        subject = request.POST.get("subject")
        message = request.POST.get("message")

        if name and email and subject and message:
            try:
                # ===============================
                # 1️⃣ Send email to YOU (the admin)
                # ===============================
                html_content = format_html(
                    """
                    <div style="font-family: Arial, sans-serif; padding: 20px; color: #333;">
                        <h2 style="color: #2c3e50;">📩 New Message from Contact Form</h2>
                        <p><strong>Name:</strong> {}</p>
                        <p><strong>Email:</strong> {}</p>
                        <p><strong>Subject:</strong> {}</p>
                        <hr style="border: 1px solid #eee;">
                        <p style="white-space: pre-line;">{}</p>
                        <hr style="border: 1px solid #eee;">
                        <p style="font-size: 12px; color: #888;">
                            Sent from your Django website contact form.
                        </p>
                    </div>
                    """,
                    name, email, subject, message
                )

                admin_email = EmailMultiAlternatives(
                    subject=f"{subject} - from {name}",
                    body=f"From: {name} <{email}>\n\nMessage:\n{message}",
                    from_email="rubayitap7@gmail.com",  # your authenticated Gmail
                    to=["rubayitap7@gmail.com"],  # your inbox
                    reply_to=[email],  # lets you reply directly to sender
                )
                admin_email.attach_alternative(html_content, "text/html")
                admin_email.send(fail_silently=False)

                # ===============================
                # 2️⃣  Auto-reply to the sender
                # ===============================
                reply_subject = "✅ Thank you for contacting us!"
                reply_message = format_html(
                    """
                    <div style="font-family: Arial, sans-serif; padding: 20px;">
                        <h2 style="color: #2c3e50;">Hello {},</h2>
                        <p>We’ve received your message and will get back to you as soon as possible.</p>
                        <p style="margin-top: 20px;">Here’s a copy of your message:</p>
                        <blockquote style="border-left: 3px solid #2c3e50; padding-left: 10px; color: #555;">
                            {}
                        </blockquote>
                        <p style="margin-top: 30px; color: #666;">
                            — The ShopiZ Team<br>
                            <small>This is an automated confirmation message. Please do not reply.</small>
                        </p>
                    </div>
                    """,
                    name, message
                )

                user_reply = EmailMultiAlternatives(
                    subject=reply_subject,
                    body=f"Hello {name},\n\nWe’ve received your message:\n\n{message}\n\n— The ShopiZ Team",
                    from_email="rubayitap7@gmail.com",  # same sender
                    to=[email],  # send to the user
                )
                user_reply.attach_alternative(reply_message, "text/html")
                user_reply.send(fail_silently=False)

                message_sent = True

            except Exception as e:
                error_message = str(e)
        else:
            error_message = "⚠️ All fields are required."

    return render(request, "messages/send_email_manual.html", {
        "message_sent": message_sent,
        "error_message": error_message,
        "categories":categories,
        "version":version,
    })
