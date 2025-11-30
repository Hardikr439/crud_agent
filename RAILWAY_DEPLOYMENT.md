# Railway Deployment Guide

This guide will help you deploy your CRUD AI Agent Service to Railway.

## Prerequisites

1. A [Railway account](https://railway.app/)
2. Railway CLI installed (optional, for CLI deployment)
3. Your MongoDB connection string
4. Your Gemini API key
5. Your Masumi payment service credentials

## Deployment Methods

### Method 1: Deploy via Railway Dashboard (Recommended)

1. **Push your code to GitHub**
   ```bash
   git add .
   git commit -m "Add Railway deployment configuration"
   git push origin main
   ```

2. **Create a new project on Railway**
   - Go to [Railway Dashboard](https://railway.app/dashboard)
   - Click "New Project"
   - Select "Deploy from GitHub repo"
   - Select your repository
   - Railway will automatically detect your Python app

3. **Configure Environment Variables**
   
   In your Railway project settings, add these environment variables:

   **Payment Service (Required)**
   ```
   PAYMENT_SERVICE_URL=http://localhost:3001/api/v1
   PAYMENT_API_KEY=your_payment_api_key
   ```

   **Agent Configuration (Required)**
   ```
   AGENT_IDENTIFIER=your_agent_identifier
   PAYMENT_AMOUNT=1000000
   PAYMENT_UNIT=lovelace
   SELLER_VKEY=your_seller_vkey
   ```

   **Gemini API (Required)**
   ```
   GEMINI_API_KEY=your_gemini_api_key
   ```

   **Network (Required)**
   ```
   NETWORK=Preprod
   ```

   **MongoDB (Required)**
   ```
   TEST_DATABASE_URL=your_mongodb_connection_string
   TEST_DATABASE_NAME=your_database_name
   ```

   **Purchaser Wallet (Optional, for testing)**
   ```
   PURCHASER_API_KEY=your_purchaser_api_key
   PURCHASER_WALLET_ADDRESS=your_wallet_address
   ```

   **OpenAI (Optional, if used)**
   ```
   OPENAI_API_KEY=your_openai_api_key
   ```

4. **Deploy**
   - Railway will automatically build and deploy your application
   - Once deployed, you'll get a public URL like: `https://your-app.railway.app`

### Method 2: Deploy via Railway CLI

1. **Install Railway CLI**
   ```bash
   npm i -g @railway/cli
   ```

2. **Login to Railway**
   ```bash
   railway login
   ```

3. **Initialize Railway in your project**
   ```bash
   cd crud_agent
   railway init
   ```

4. **Add environment variables**
   ```bash
   railway variables set GEMINI_API_KEY=your_key
   railway variables set PAYMENT_SERVICE_URL=your_url
   railway variables set AGENT_IDENTIFIER=your_identifier
   # ... add all other variables
   ```

5. **Deploy**
   ```bash
   railway up
   ```

## Configuration Files Explained

### `railway.json`
Defines build and deployment configuration:
- **buildCommand**: Installs Python dependencies
- **startCommand**: Starts the FastAPI server
- **healthcheckPath**: Used by Railway to check if app is running
- **restartPolicy**: Automatically restarts on failure

### `Procfile`
Alternative way to define the start command. Railway uses this if `railway.json` is not present.

### `runtime.txt`
Specifies Python version (3.11)

### `.railwayignore`
Lists files/folders to exclude from deployment (similar to `.gitignore`)

### `requirements.txt`
Updated to include `pymongo` for MongoDB connectivity and `uvicorn[standard]` for better performance.

## Post-Deployment

### Access Your API

Once deployed, your API will be available at:
```
https://your-app.railway.app
```

### API Endpoints

- **API Documentation**: `https://your-app.railway.app/docs`
- **Health Check**: `https://your-app.railway.app/health`
- **Availability**: `https://your-app.railway.app/availability`
- **Status**: `https://your-app.railway.app/status?job_id=<job_id>`
- **Input Schema**: `https://your-app.railway.app/input_schema`
- **Start Job**: `POST https://your-app.railway.app/start_job`

### Testing Your Deployment

1. **Check health**:
   ```bash
   curl https://your-app.railway.app/health
   ```

2. **Check availability**:
   ```bash
   curl https://your-app.railway.app/availability
   ```

3. **Start a CRUD job**:
   ```bash
   curl -X POST https://your-app.railway.app/start_job \
     -H "Content-Type: application/json" \
     -d '{
       "identifier_from_purchaser": "test_user_123",
       "input_data": {
         "query": "List all collections",
         "database_url": "your_mongodb_url",
         "role": "employee",
         "database_name": "test_db"
       }
     }'
   ```

## MongoDB Setup

### Option 1: Use MongoDB Atlas (Recommended)

1. Create a free cluster at [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
2. Get your connection string
3. Add it to Railway environment variables as `TEST_DATABASE_URL`
4. Whitelist Railway's IP or use `0.0.0.0/0` for testing

### Option 2: Deploy MongoDB on Railway

1. In Railway dashboard, add a new service
2. Select "MongoDB" from the database templates
3. Railway will provide connection string
4. Use this connection string in your environment variables

## Monitoring and Logs

### View Logs
```bash
railway logs
```

Or view logs in Railway Dashboard under "Deployments" → Select deployment → "Logs"

### View Metrics
Railway Dashboard shows:
- CPU usage
- Memory usage
- Network traffic
- Request metrics

## Troubleshooting

### Build Fails
- Check `requirements.txt` for any incompatible packages
- Ensure Python version in `runtime.txt` is supported
- Check Railway build logs for specific errors

### Application Crashes
- Check environment variables are set correctly
- View logs: `railway logs`
- Ensure MongoDB connection string is valid
- Verify Gemini API key is valid

### Health Check Fails
- Ensure `/health` endpoint is accessible
- Check if the app is binding to `0.0.0.0` not `127.0.0.1`
- Verify PORT environment variable is being used

### MongoDB Connection Issues
- Whitelist Railway's IP in MongoDB Atlas
- Test connection string locally first
- Check if database name is correct

## Environment Variables Reference

| Variable | Required | Description |
|----------|----------|-------------|
| `GEMINI_API_KEY` | Yes | Google Gemini API key for AI operations |
| `PAYMENT_SERVICE_URL` | Yes | Masumi payment service URL |
| `PAYMENT_API_KEY` | Yes | Masumi payment API key |
| `AGENT_IDENTIFIER` | Yes | Your agent's unique identifier |
| `SELLER_VKEY` | Yes | Seller verification key |
| `NETWORK` | Yes | Blockchain network (Preprod/Mainnet) |
| `TEST_DATABASE_URL` | Yes | MongoDB connection string |
| `TEST_DATABASE_NAME` | Yes | MongoDB database name |
| `PAYMENT_AMOUNT` | No | Payment amount (default: 1000000) |
| `PAYMENT_UNIT` | No | Payment unit (default: lovelace) |
| `PORT` | No | Port to run on (Railway sets this automatically) |

## Scaling

Railway supports automatic scaling. Configure in:
- Dashboard → Project → Settings → Resources
- Adjust CPU, Memory, and replicas as needed

## Custom Domain (Optional)

1. Go to Railway Dashboard → Your Project → Settings
2. Click "Add Domain"
3. Add your custom domain
4. Update your DNS settings as instructed

## Security Best Practices

1. **Never commit `.env` file** - Use Railway environment variables
2. **Use MongoDB access controls** - Whitelist only necessary IPs
3. **Enable HTTPS** - Railway provides this by default
4. **Rotate API keys regularly** - Update in Railway dashboard
5. **Monitor logs** - Watch for suspicious activity
6. **Use strong passwords** - For MongoDB and API keys

## Cost Estimation

Railway offers:
- **Free Trial**: $5 credit
- **Hobby Plan**: $5/month + usage
- **Pro Plan**: $20/month + usage

Estimated monthly cost for this app:
- Small traffic: ~$5-10
- Medium traffic: ~$15-25
- High traffic: ~$30-50

## Support

- Railway Documentation: https://docs.railway.app
- Railway Discord: https://discord.gg/railway
- MongoDB Atlas Support: https://www.mongodb.com/support
- Gemini API Docs: https://ai.google.dev/docs

## Next Steps

After successful deployment:
1. Test all endpoints thoroughly
2. Set up monitoring alerts
3. Configure custom domain (optional)
4. Set up CI/CD for automatic deployments
5. Monitor costs and optimize resources
6. Add backup strategy for MongoDB data
