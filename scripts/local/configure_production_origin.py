"""Add the canonical AERIQ production origin; preserve existing CORS and Cognito settings.
Run under an existing authorized administrator profile; never prints credentials.
Defaults to read-only plan. No ingestion, deployment or IAM modification.
"""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

import boto3

ORIGIN = 'https://frontend-tv5r.vercel.app'
API_ID = 'tjgx4x7o84'
POOL_ID = 'ap-southeast-2_Ig3Q2eKFK'
CLIENT_ID = '4qpb8gegkka0n4mihvrfv99tel'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', required=True, help='Existing AWS administrator profile')
    parser.add_argument('--apply', action='store_true', help='Apply the reviewed additive changes')
    args = parser.parse_args()
    os.umask(0o077)
    session = boto3.Session(profile_name=args.profile, region_name='ap-southeast-2')
    gateway = session.client('apigatewayv2')
    cognito = session.client('cognito-idp')
    api = gateway.get_api(ApiId=API_ID)
    client = cognito.describe_user_pool_client(UserPoolId=POOL_ID, ClientId=CLIENT_ID)['UserPoolClient']
    before = Path(tempfile.mkdtemp(prefix='aeriq-6d-origin-backup-'))
    (before / 'api.private.json').write_text(json.dumps(api, default=str, indent=2))
    (before / 'cognito.private.json').write_text(json.dumps(client, default=str, indent=2))
    cors = dict(api.get('CorsConfiguration', {}))
    origins = list(cors.get('AllowOrigins', []))
    assert '*' not in origins, 'Unexpected wildcard requires separate review'
    cors['AllowOrigins'] = list(dict.fromkeys([*origins, ORIGIN]))
    supported = cognito.meta.service_model.operation_model('UpdateUserPoolClient').input_shape.members
    update = {key: value for key, value in client.items() if key in supported}
    update.update(UserPoolId=POOL_ID, ClientId=CLIENT_ID)
    for key in ('CallbackURLs', 'LogoutURLs'):
        update[key] = list(dict.fromkeys([*client.get(key, []), ORIGIN]))
    print(json.dumps({'origin': ORIGIN, 'mode': 'apply' if args.apply else 'plan',
                      'preserved_cors_origins': origins,
                      'callback_addition': ORIGIN, 'logout_addition': ORIGIN,
                      'private_backup_directory': str(before)}))
    if not args.apply:
        return
    if cors != api.get('CorsConfiguration', {}):
        gateway.update_api(ApiId=API_ID, CorsConfiguration=cors)
    if any(update[key] != client.get(key, []) for key in ('CallbackURLs', 'LogoutURLs')):
        cognito.update_user_pool_client(**update)
    actual_api = gateway.get_api(ApiId=API_ID)
    actual_client = cognito.describe_user_pool_client(UserPoolId=POOL_ID, ClientId=CLIENT_ID)['UserPoolClient']
    assert actual_api.get('CorsConfiguration') == cors, 'CORS readback differs'
    for key, value in update.items():
        assert actual_client.get(key) == value, f'Cognito setting changed unexpectedly: {key}'
    for key, value in api.items():
        if key not in {'ResponseMetadata', 'CorsConfiguration'}:
            assert actual_api.get(key) == value, f'API setting changed unexpectedly: {key}'
    (before / 'verified.json').write_text(json.dumps({'origin': ORIGIN, 'cors_verified': True,
        'cognito_settings_preserved': True, 'callbacks_verified': True, 'logout_verified': True}, indent=2))
    print('Verified: exact origin added; existing CORS and Cognito app-client settings preserved.')


if __name__ == '__main__':
    main()
