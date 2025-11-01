import json
import stripe
import boto3
import os
from decimal import Decimal

# Configure
stripe.api_key = os.environ.get('STRIPE_KEY')
stripe_webhook_secret = os.environ.get('STRIPE_WEBHOOK_SECRET')

ORDERS_TABLE = os.environ.get("TABLE_ORDERS")
USERS_TABLE = os.environ.get("TABLE_USERS")


dynamodb = boto3.resource('dynamodb')
orders_table = dynamodb.Table(ORDERS_TABLE)
users_table = dynamodb.Table(USERS_TABLE)


def generate_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "OPTIONS,POST,GET",
        },
        "body": json.dumps(body),
    }


def lambda_handler(event, context):
    payload = event['body']
    sig_header = event['headers'].get('Stripe-Signature')
    print(event)
    try:
        stripe_event = stripe.Webhook.construct_event(
            payload, sig_header, stripe_webhook_secret
        )
    except stripe.error.SignatureVerificationError as e:
        print(f"⚠️  Webhook signature verification failed: {e}")
        return generate_response(400,{'message':'Invalid signature'})

    if stripe_event['type'] == 'checkout.session.completed':
        session = stripe_event['data']['object']
        metadata = session.get('metadata', {})
        order_id = metadata.get('order_id')
        email_id = metadata.get('user')
        quantity = metadata.get('quantity')
        total_pages = metadata.get('pages_total')
        unit_price = metadata.get('unit_price')
        # total_amount = metadata.get('total_amount')
        item_name = metadata.get('item_name')
        subtotal = session['amount_subtotal']
        total_amount = session['amount_total']
        currency = session['currency']
        customer_id = session['customer']
        customer_details = session['customer_details']
        email = customer_details['email']
        name = customer_details['name']
        phone = customer_details['phone']
        tax_ids = customer_details['tax_ids']

        # Get the payment intent or payment method from the session
        payment_intent_id = session.get('payment_intent')
        if payment_intent_id:
            payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)
            payment_method_id = payment_intent.payment_method
        else:
            # If the payment method is directly available
            payment_method_id = session.get('payment_method')

        vat_number = None
        try:
            
            tax_id_list = stripe.Customer.list_tax_ids(customer_id)
            if tax_id_list.data and len(tax_id_list.data) > 0:
                vat_number = tax_id_list.data[0].value
        except Exception as e:
            print(f"Failed to retrieve tax IDs: {e}")




        address = customer_details['address'] # city, country, line1,line2, postal_code,state
        

        if not order_id or not email_id:
            print(f"❌ Missing metadata: {metadata}")
            return generate_response(400,{'message':'Missing metadata'})
            

        try:
            orders_table.update_item(
                    Key={'order_id': order_id},
                    UpdateExpression="SET #s = :paid, #pages = :pages",
                    ExpressionAttributeNames={
                        '#s': 'status',
                        '#pages': 'pages'
                    },
                    ExpressionAttributeValues={
                        ':paid': 'PAID',
                        ':pages': Decimal(total_pages) 
                    }
                )

            # 2. Fetch quantity from the order (must exist in DB)
            order = orders_table.get_item(Key={'order_id': order_id})
            quantity = order['Item'].get('quantity', 0)
            
           
            quantity = int(quantity)
            if quantity > 0:
                # 3. Increment user.pages_available
                users_table.update_item(
                    Key={'email': email_id},
                    UpdateExpression="SET pages_available = if_not_exists(pages_available, :zero) + :qty",
                    ExpressionAttributeValues={
                        ':qty': Decimal(total_pages) ,
                        ':zero': 0
                    }
                )
            print(f"✅ Order {order_id} completed")
            

            return generate_response(200,{'message':'Order completed'})

        except Exception as e:
            print(f"❌ Error processing webhook: {e}")
            return generate_response(500,{'message': "Server error"})
           
    return generate_response(200,{'message': "Event ignored"})
