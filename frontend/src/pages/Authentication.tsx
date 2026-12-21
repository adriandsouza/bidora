import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import { Button } from "../components/ui/button";
import { api } from "../lib/api";

import { ErrorBox } from "../components/marketplace";

const authSchema = z.object({
  email: z.string().email(),
  password: z.string().min(12, "Use at least 12 characters").max(128),
  name: z.string().optional(),
});

export function Auth({ register = false }: { register?: boolean }) {
  const {
    register: field,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof authSchema>>({
    resolver: zodResolver(authSchema),
  });
  const [error, setError] = useState<unknown>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  return (
    <section className="auth-layout">
      <div className="auth-image">
        <img src="/images/furniture.jpg" alt="A welcoming living space" />
        <h2>
          Find something
          <br />
          that feels like you.
        </h2>
      </div>
      <form
        className="auth-form"
        onSubmit={handleSubmit(async (values) => {
          setError(undefined);
          try {
            await api("/auth/" + (register ? "register" : "login"), {
              method: "POST",
              body: JSON.stringify(
                register
                  ? values
                  : { email: values.email, password: values.password },
              ),
            });
            await qc.cancelQueries();
            qc.removeQueries({
              predicate: (query) => query.queryKey[0] !== "me",
            });
            await qc.invalidateQueries({ queryKey: ["me"] });
            navigate("/");
          } catch (e) {
            setError(e);
          }
        })}
      >
        <p className="eyebrow">WELCOME TO BIDORA</p>
        <h1>
          {register ? "Make yourself at home." : "Good to see you again."}
        </h1>
        <p className="muted">
          {register
            ? "Create an account to bid, buy and discover."
            : "Sign in to your next great find."}
        </p>
        {register && (
          <label>
            Your name
            <input
              {...field("name")}
              required
              minLength={2}
              autoComplete="name"
            />
          </label>
        )}
        <label>
          Email address
          <input {...field("email")} type="email" autoComplete="email" />
        </label>
        <ErrorBox error={errors.email && new Error(errors.email.message)} />
        <label>
          Password
          <input
            {...field("password")}
            type="password"
            autoComplete={register ? "new-password" : "current-password"}
          />
        </label>
        <ErrorBox
          error={errors.password && new Error(errors.password.message)}
        />
        <ErrorBox error={error} />
        <Button disabled={isSubmitting}>
          {isSubmitting
            ? "Please wait…"
            : register
              ? "Create account"
              : "Sign in"}
        </Button>
        <p>
          {register ? "Already have an account?" : "New to Bidora?"}{" "}
          <Link to={register ? "/login" : "/register"}>
            {register ? "Sign in" : "Create an account"}
          </Link>
        </p>
      </form>
    </section>
  );
}
