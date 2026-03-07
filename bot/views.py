from .sbert import SBERTIndex
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.exceptions import PermissionDenied
import json
from .models import Conversation, Message

User = get_user_model()

@login_required

def start_chat(request, user_id):
    """
    Start a chat with another user. 
    For support agents: user_id should be a client ID
    For clients: user_id should be a support agent ID
    """
    try:
        current_user = request.user
        
        if current_user.role == 'support':
            # Support agent wants to chat with a client
            other_user = User.objects.get(id=user_id, role="client")
            conversation, created = Conversation.objects.get_or_create(
                client=other_user,
                support=current_user
            )
        else:
            # Client wants to chat with a support agent
            other_user = User.objects.get(id=user_id, role="support")
            conversation, created = Conversation.objects.get_or_create(
                client=current_user,
                support=other_user
            )
            
        return redirect("chat_room", conversation_id=conversation.id)
        
    except User.DoesNotExist:
        return render(request, 'chat/error.html', {
            'error_message': 'User not found or has incorrect role.'
        })
    except Exception as e:
        return render(request, 'chat/error.html', {
            'error_message': f'Error starting chat: {str(e)}'
        })
@login_required
def chat_room(request, conversation_id):
    conversation = get_object_or_404(Conversation, id=conversation_id)

    # Role-based access control
    if request.user not in [conversation.client, conversation.support]:
        raise PermissionDenied("You don't have access to this conversation")

    # Fetch all previous messages ordered by timestamp
    messages = Message.objects.filter(conversation=conversation).order_by("timestamp")

    return render(request, "chat/chat.html", {
        "conversation": conversation,
        "messages": messages,
        "username": request.user.username
    })

@login_required
def dashboard(request):
    user = request.user
    
    if user.role == 'support':
        # For support users: show their conversations and all clients
        conversations = Conversation.objects.filter(support=user).order_by('-created_at')
        clients = User.objects.filter(role="client").exclude(id=user.id)  # Exclude self
        
        # Fetch last message for each conversation
        conversation_data = []
        for conv in conversations:
            last_msg = conv.messages.order_by('-timestamp').first()
            conversation_data.append({
                'conversation': conv,
                'last_message': last_msg.content if last_msg else 'No messages yet',
                'last_sender': last_msg.sender.username if last_msg else '',
                'last_time': last_msg.timestamp if last_msg else conv.created_at,
            })
            
        context = {
            'conversation_data': conversation_data,
            'clients': clients,
            'user_role': 'support'
        }
        
    else:
        # For clients: show their conversations and all support agents
        conversations = Conversation.objects.filter(client=user).order_by('-created_at')
        supports = User.objects.filter(role="support")  # Only show support users
        
        # Fetch last message for each conversation
        conversation_data = []
        for conv in conversations:
            last_msg = conv.messages.order_by('-timestamp').first()
            conversation_data.append({
                'conversation': conv,
                'last_message': last_msg.content if last_msg else 'No messages yet',
                'last_sender': last_msg.sender.username if last_msg else '',
                'last_time': last_msg.timestamp if last_msg else conv.created_at,
            })
            
        context = {
            'conversation_data': conversation_data,
            'supports': supports,
            'user_role': 'client'
        }
    
    return render(request, 'chat/dashboard.html', context)

# API endpoint to get conversation messages
@login_required
def get_conversation_messages(request, conversation_id):
    try:
        conversation = get_object_or_404(Conversation, id=conversation_id)
        
        if request.user not in [conversation.client, conversation.support]:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        messages = Message.objects.filter(conversation=conversation).order_by('timestamp')
        messages_data = [{
            'id': msg.id,
            'sender': msg.sender.username,
            'sender_id': msg.sender.id,
            'content': msg.content,
            'timestamp': msg.timestamp.isoformat(),
            'is_own': msg.sender == request.user
        } for msg in messages]
        
        return JsonResponse({
            'success': True,
            'messages': messages_data,
            'conversation_id': conversation_id,
            'current_user': request.user.username
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e), 'success': False}, status=500)

# API endpoint to send messages (WebSocket fallback)
@csrf_exempt
@require_POST
@login_required
def send_message_api(request, conversation_id):
    try:
        conversation = get_object_or_404(Conversation, id=conversation_id)
        
        if request.user not in [conversation.client, conversation.support]:
            return JsonResponse({'error': 'Unauthorized', 'success': False}, status=403)
        
        # Parse JSON data
        try:
            data = json.loads(request.body)
            message_content = data.get('message', '').strip()
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON', 'success': False}, status=400)
        
        if not message_content:
            return JsonResponse({'error': 'Message cannot be empty', 'success': False}, status=400)
        
        # Determine recipient
        if request.user == conversation.client:
            recipient = conversation.support
        else:
            recipient = conversation.client
        
        # Save message to database
        message = Message.objects.create(
            conversation=conversation,
            sender=request.user,
            recipient=recipient,
            content=message_content
        )
        
        # Return success response
        return JsonResponse({
            'success': True,
            'message': {
                'id': message.id,
                'content': message.content,
                'sender': message.sender.username,
                'sender_id': message.sender.id,
                'timestamp': message.timestamp.isoformat(),
                'is_own': True
            }
        })
        
    except Conversation.DoesNotExist:
        return JsonResponse({'error': 'Conversation not found', 'success': False}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e), 'success': False}, status=500)

# Health check endpoint for WebSocket
@login_required
def websocket_status(request, conversation_id):
    """Check if WebSocket connection is available"""
    try:
        conversation = get_object_or_404(Conversation, id=conversation_id)
        
        if request.user not in [conversation.client, conversation.support]:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        return JsonResponse({
            'websocket_available': True,
            'conversation_id': conversation_id,
            'user_has_access': True
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
    

# @login_required
# def start_bot_chat(request):
#     """Start a chat with the chatbot"""
#     try:
#         bot_user = User.objects.get(username="chatbot")
#         if request.user.role == 'client':
#             conversation, created = Conversation.objects.get_or_create(
#                 client=request.user,
#                 support=bot_user
#             )
#             return redirect("chat_room", conversation_id=conversation.id)
#         else:
#             return render(request, 'chat/error.html', {
#                 'error_message': 'Only clients can chat with the bot.'
#             })
#     except User.DoesNotExist:
#         return render(request, 'chat/error.html', {
#             'error_message': 'Chatbot is not available.'
#         })

@login_required
def start_bot_chat(request):
    """Start a chat with the chatbot and get semantic KB reply"""
    try:
        bot_user = User.objects.get(username="chatbot")

        # Only clients can chat with the bot
        if request.user.role != 'client':
            return render(request, 'chat/error.html', {
                'error_message': 'Only clients can chat with the bot.'
            })

        # Get or create conversation
        conversation, created = Conversation.objects.get_or_create(
            client=request.user,
            support=bot_user
        )

        # If it's a POST request with a message
        if request.method == "POST":
            import json
            try:
                data = json.loads(request.body)
                message_content = data.get('message', '').strip()
            except json.JSONDecodeError:
                return JsonResponse({'error': 'Invalid JSON', 'success': False}, status=400)

            if not message_content:
                return JsonResponse({'error': 'Message cannot be empty', 'success': False}, status=400)

            # Save client message
            Message.objects.create(
                conversation=conversation,
                sender=request.user,
                recipient=bot_user,
                content=message_content
            )

            # Query SBERT knowledge base
            from .sbert import SBERTIndex
            top_matches = SBERTIndex.query(message_content, top_k=5)

            # Pick top match as bot reply
            bot_reply = top_matches[0] if top_matches else "I am not sure how to answer that."

            # Save bot reply message
            Message.objects.create(
                conversation=conversation,
                sender=bot_user,
                recipient=request.user,
                content=bot_reply
            )

            return JsonResponse({
                'success': True,
                'bot_reply': bot_reply,
                'top_matches': top_matches
            })

        # For GET requests, redirect to chat room
        return redirect("chat_room", conversation_id=conversation.id)

    except User.DoesNotExist:
        return render(request, 'chat/error.html', {
            'error_message': 'Chatbot is not available.'
        })
    except Exception as e:
        return render(request, 'chat/error.html', {
            'error_message': f'Error starting chat: {str(e)}'
        })
