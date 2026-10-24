# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

from typing import Optional
from eth_account import Account
from eth_account.messages import encode_defunct
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction
from solders.message import MessageV0


class EVMSessionSigner:
    """Manages session keys for EVM-compatible chains (Base)."""

    def __init__(self, private_key: Optional[str] = None):
        if private_key:
            self.account = Account.from_key(private_key)
        else:
            # Generate an ephemeral wallet for the session if no key is provided
            self.account = Account.create()

    @property
    def address(self) -> str:
        return self.account.address

    def sign_message(self, message_text: str) -> str:
        """Signs a text message (EIP-191)."""
        message = encode_defunct(text=message_text)
        signed = Account.sign_message(message, private_key=self.account.key)
        return signed.signature.hex()


class SolanaSessionSigner:
    """Manages session keys for Solana."""

    def __init__(self, secret_key_bytes: Optional[bytes] = None):
        if secret_key_bytes:
            self.keypair = Keypair.from_bytes(secret_key_bytes)
        else:
            # Generate a new ephemeral Keypair for the session
            self.keypair = Keypair()

    @property
    def pubkey(self) -> str:
        return str(self.keypair.pubkey())

    def sign_transaction(self, blockhash: str, instructions: list) -> VersionedTransaction:
        """Creates and signs a Solana transaction."""
        from solders.hash import Hash

        compiled_message = MessageV0.try_compile(
            payer=self.keypair.pubkey(),
            instructions=instructions,
            address_lookup_table_accounts=[],
            recent_blockhash=Hash.from_string(blockhash)
        )
        tx = VersionedTransaction(compiled_message, [self.keypair])
        return tx


class SessionKeyClientWrapper:
    """
    Universal cross-chain wrapper client for managing agent
    session keys across Base and Solana networks.
    """

    def __init__(self, evm_private_key: Optional[str] = None, solana_secret_key: Optional[bytes] = None):
        self.evm = EVMSessionSigner(evm_private_key)
        self.solana = SolanaSessionSigner(solana_secret_key)

    def sign_message(self, message_text: str) -> str:
        """Convenience method to sign a message using the EVM signer by default."""
        return self.evm.sign_message(message_text)

    def get_info(self) -> dict:
        """Returns public addresses of active session keys."""
        return {
            "evm_address": self.evm.address,
            "solana_pubkey": self.solana.pubkey
        }