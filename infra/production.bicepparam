using 'main.bicep'

param prefix = 'forsa'
param appEnv = 'production'
param image = readEnvironmentVariable('IMAGE')
param allowedHosts = readEnvironmentVariable('ALLOWED_HOSTS')
param corsOrigins = readEnvironmentVariable('CORS_ORIGINS')
param emailFrom = readEnvironmentVariable('EMAIL_FROM')

// `python -m app.keys` makes the three keys. Keep them in a password manager as well:
// without PROOF_PEPPER and QR_SIGNING_KEY a restored backup cannot check open pickups.
param databasePassword = readEnvironmentVariable('DATABASE_PASSWORD')
param jwtSecretKey = readEnvironmentVariable('JWT_SECRET_KEY')
param proofPepper = readEnvironmentVariable('PROOF_PEPPER')
param qrSigningKey = readEnvironmentVariable('QR_SIGNING_KEY')
param acsConnectionString = readEnvironmentVariable('ACS_CONNECTION_STRING')
