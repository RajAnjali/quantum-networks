# Nodes
- Verifier 0
- Verifier 1
- Prover

# Protocol steps (1D QPV single round (inspired by BB84))

1. Verfier0 and Verfier1 jointly samples random bits x and theta in {0,1}

2. Verfier0 sends a BB84 qubit (encoding of x in the basis theta) to the Prover such that it arrives at the claimed position pos at time t_star

3. Verfier1 sends the basis theta to Prover such that it arrives at the claimed position at time t_star

4. Prover measures the qubit in basis theta

5. Prover immediately broadcasts the same result to both verifiers (Let the bit received by Verifier0 be 'a' and bit received by Verfier1 be 'b')

6. Verfier1 forwards bit b to Verfier0. 

7. Verfier0 accepts if each of them receives a = b at the time consistent with P being at the claimed position pos


Reference: "Lecture Notes: Quantum Position Verification"